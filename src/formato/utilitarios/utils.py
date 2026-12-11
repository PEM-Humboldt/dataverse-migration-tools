import re
import traceback

DOI_IN_URL = re.compile(r"(?:doi[:/]|doi\.org/)(10\.\d+/[^\s?&#]+)", re.IGNORECASE)

def normalize_string(texto):
    # Unifica saltos de línea (\r\n, \r, \n) a \n
    texto = re.sub(r"\r\n?|\n", "\n", texto)
    # Colapsa múltiples saltos de línea en uno solo
    texto = re.sub(r"\n+", "\n", texto)
    # Quita espacios/tabs alrededor de cada salto de línea
    texto = re.sub(r"[ \t]*\n[ \t]*", "\n", texto)
    # Colapsa múltiples espacios o tabs horizontales en un espacio
    texto = re.sub(r"[ \t]+", " ", texto)
    return texto.strip()

def inventory_key(url):
    """Return the dataset identifier («doi:10.xxxx/XXXXXX») found in an inventory URL, or None."""
    match = DOI_IN_URL.search(str(url or ""))
    return f"doi:{match.group(1).rstrip('/.')}" if match else None

def format_error(e):
    tb = traceback.extract_tb(e.__traceback__)[-1]
    linea = f"{tb.name}() -> {tb.line}"

    return f"{type(e).__name__}: {e} en: [{linea}]"