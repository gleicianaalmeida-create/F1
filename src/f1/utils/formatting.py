"""Formatação de valores para exibição."""


def fmt_laptime(seconds: float | None) -> str:
    """Formata segundos como `m:ss.sss` (ou `h:mm:ss.sss` acima de uma hora).

    Args:
        seconds: Duração em segundos.

    Returns:
        Texto formatado, ou `—` quando não há valor.
    """
    if seconds is None:
        return "—"
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{int(hours)}:{int(minutes):02d}:{secs:06.3f}"
    return f"{int(minutes)}:{secs:06.3f}"
