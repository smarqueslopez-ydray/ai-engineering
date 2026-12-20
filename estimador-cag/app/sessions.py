"""Estado de las sesiones de conversación: historial y metadata del proyecto.

Hasta la Sesión 4 el estimador era transaccional: cada petición empezaba de
cero. Ahora cada conversación con un cliente es una sesión que recuerda dos
cosas distintas, que se gestionan por separado:

- El historial (ConversationHistory): los últimos turnos de la conversación,
  que viajan al LLM en cada llamada con una ventana deslizante.
- La metadata (ProjectMetadata): los hechos del proyecto que hay que recordar
  aunque su turno ya haya salido de la ventana. Se inyecta en el system prompt.

Las sesiones viven en un diccionario en la memoria del proceso, sin base de
datos. Se acepta perderlas, por estos motivos:

- Es un ejercicio con un solo proceso y un solo usuario a la vez: no hace falta
  que una conversación sobreviva a un reinicio.
- Con `uvicorn --reload` cada cambio de código reinicia el proceso y borra las
  sesiones; con varios workers, cada uno tendría su propio diccionario y una
  sesión creada en uno no existiría en otro.
- En producción irían a un almacén compartido y persistente (Redis o una base
  de datos), con caducidad para no acumular sesiones abandonadas.
"""

from dataclasses import dataclass, field
from uuid import uuid4

from pydantic import BaseModel, Field

from app.config import get_settings


class ProjectMetadata(BaseModel):
    """Hechos del proyecto en curso, separados del historial.

    Empieza vacía (primera llamada de la sesión) y se actualiza tras cada
    turno. Es la memoria que sobrevive a la ventana deslizante.

    Attributes:
        project_name: Nombre del proyecto, si se ha dicho.
        assumed_team_size: Tamaño del equipo que se da por hecho.
        mentioned_technologies: Tecnologías mencionadas en la conversación.
        agreed_scope: Alcance acordado hasta el momento, en texto libre.
    """

    project_name: str | None = None
    assumed_team_size: int | None = None
    # default_factory: cada sesión tiene su propia lista (no una compartida).
    mentioned_technologies: list[str] = Field(default_factory=list)
    agreed_scope: str | None = None


class ConversationHistory:
    """Historial de la conversación con ventana deslizante.

    Guarda solo los turnos (pares user + assistant), nunca el system prompt:
    el system se recibe ya renderizado al pedir la lista de mensajes, para que
    lleve siempre la metadata del momento. Así el historial no depende de las
    plantillas (renderizarlas es trabajo de app/prompts/loader.py).

    La ventana cuenta la pregunta nueva como un turno más: con max_turns = 6 se
    guardan los 5 últimos turnos completos y en cada llamada se envían esos 5
    más la pregunta nueva. Al pasarse, se descartan los turnos más antiguos.

    Attributes:
        max_turns: Turnos que se envían al LLM en cada llamada, contando el
            nuevo.
    """

    def __init__(self, max_turns: int | None = None) -> None:
        """Crea un historial vacío.

        Args:
            max_turns: Tamaño de la ventana en turnos, contando el nuevo. Si
                no se indica, se usa MAX_TURNS de la configuración.

        Raises:
            ValueError: Si max_turns es menor que 1.
        """
        if max_turns is None:
            max_turns = get_settings().MAX_TURNS
        if max_turns < 1:
            raise ValueError("max_turns debe ser al menos 1")
        self.max_turns = max_turns
        # Cada elemento es un turno completo: (mensaje del usuario, respuesta).
        self._turns: list[tuple[str, str]] = []

    @property
    def stored_turns(self) -> int:
        """Número de turnos completos guardados."""
        return len(self._turns)

    def add_turn(self, user_message: str, assistant_message: str) -> None:
        """Guarda un turno completo y aplica la ventana.

        Se añade el par entero de una vez: así nunca queda una respuesta sin
        su pregunta, y si la llamada al LLM falla no se guarda nada a medias.

        Args:
            user_message: Lo que envió el usuario en ese turno.
            assistant_message: Lo que respondió el modelo.
        """
        self._turns.append((user_message, assistant_message))
        # Se guardan max_turns - 1 turnos: el hueco que queda es la pregunta
        # nueva de la siguiente llamada.
        keep = self.max_turns - 1
        if len(self._turns) > keep:
            self._turns = self._turns[len(self._turns) - keep :]

    def to_messages_list(
        self, system_prompt: str, user_message: str
    ) -> list[dict[str, str]]:
        """Devuelve los mensajes listos para la API del LLM.

        Orden: el system prompt (siempre el primero), los turnos guardados del
        más antiguo al más reciente y, al final, la pregunta nueva.

        Args:
            system_prompt: System prompt ya renderizado con la metadata actual.
            user_message: Pregunta nueva del usuario, todavía sin respuesta.

        Returns:
            Lista de mensajes con las claves "role" y "content".
        """
        messages = [{"role": "system", "content": system_prompt}]
        for user, assistant in self._turns:
            messages.append({"role": "user", "content": user})
            messages.append({"role": "assistant", "content": assistant})
        messages.append({"role": "user", "content": user_message})
        return messages


@dataclass
class Session:
    """Una conversación con un cliente: su id, su historial y su metadata.

    Es una dataclass y no un modelo Pydantic porque no se envía como JSON: vive
    solo en la memoria del servidor.

    Attributes:
        session_id: Identificador (UUID v4) que el cliente manda en cada
            petición.
        history: Historial con ventana deslizante.
        metadata: Hechos del proyecto, separados del historial.
    """

    session_id: str
    history: ConversationHistory = field(default_factory=ConversationHistory)
    metadata: ProjectMetadata = field(default_factory=ProjectMetadata)


# --- Almacén de sesiones -----------------------------------------------------
# Diccionario del proceso, indexado por session_id (ver el docstring del
# módulo: se pierde al reiniciar y no se comparte entre workers).
_sessions: dict[str, Session] = {}


def create_session() -> Session:
    """Crea una sesión vacía, la guarda y la devuelve.

    Returns:
        La sesión nueva, con un session_id UUID v4, el historial vacío y la
        metadata vacía.
    """
    session = Session(session_id=str(uuid4()))
    _sessions[session.session_id] = session
    return session


def get_session(session_id: str) -> Session | None:
    """Busca una sesión por su id.

    Args:
        session_id: Identificador que devolvió create_session.

    Returns:
        La sesión, o None si no existe (por ejemplo, tras reiniciar el
        servidor). Qué error devolver al cliente lo decide el router.
    """
    return _sessions.get(session_id)
