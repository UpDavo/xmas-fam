from django.conf import settings
from django.utils.crypto import constant_time_compare, salted_hmac


class ClaveService:
    """Clave de CLAVE_CREAR. Vacia: cualquiera puede crear eventos."""

    @staticmethod
    def _huella() -> str:
        return salted_hmac("clave-crear", settings.CLAVE_CREAR).hexdigest()

    @staticmethod
    def comprobar(clave: str) -> str | None:
        """Huella para recordar el permiso, o None si la clave no es."""
        if not constant_time_compare(clave.strip(), settings.CLAVE_CREAR):
            return None
        return ClaveService._huella()

    @staticmethod
    def permite(huella: str) -> bool:
        """Al cambiar la clave, los permisos anteriores dejan de servir."""
        return not settings.CLAVE_CREAR or constant_time_compare(
            huella, ClaveService._huella())
