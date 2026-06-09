from mcp.server.fastmcp import FastMCP
from openai import OpenAI
import os
import json
import fitz          # PyMuPDF — PDF
import docx          # python-docx — Word

mcp = FastMCP("deepseek")
client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com"
)

MODE_FILE = os.path.join(os.path.dirname(__file__), "deepseek_mode.json")


def _get_mode() -> bool:
    """Return True if DeepSeek economy mode is enabled."""
    try:
        with open(MODE_FILE, encoding="utf-8") as f:
            return json.load(f).get("enabled", True)
    except FileNotFoundError:
        return True  # enabled by default


def _set_mode(enabled: bool) -> None:
    with open(MODE_FILE, "w", encoding="utf-8") as f:
        json.dump({"enabled": enabled}, f)


TASK_CONFIG = {
    "summarize": {
        "system": "Summarize the provided text concisely. Return only the summary, no preamble or closing remarks.",
    },
    "extract": {
        "system": "Extract the requested data from the text. Return structured output only, no explanation.",
    },
    "filter": {
        "system": "From the provided list or text, return only items matching the given criteria. Be concise.",
    },
    "translate": {
        "system": "Translate the text accurately. Return only the translation, nothing else.",
    },
    "format": {
        "system": "Reformat the input exactly as requested. Return only the reformatted output.",
    },
    "codegen": {
        "system": "Generate clean, working code based on the description. Return only the code.",
    },
    "draft": {
        "system": "Write a draft based on the prompt. Be direct and professional. No meta-commentary.",
    },
}


def _read_pdf(path: str) -> str:
    doc = fitz.open(path)
    return "\n".join(page.get_text() for page in doc)


def _read_docx(path: str) -> str:
    doc = docx.Document(path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def _read_file(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return _read_pdf(path)
    elif ext in (".docx", ".doc"):
        return _read_docx(path)
    elif ext in (".txt", ".md", ".csv", ".json", ".xml", ".html"):
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    else:
        raise ValueError(f"Unsupported file type: {ext}. Supported: pdf, docx, txt, md, csv, json, xml, html")


def _call_deepseek(system: str, user: str) -> str:
    response = client.chat.completions.create(
        model="deepseek-v4-pro",
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return response.choices[0].message.content


# ── Mode management ────────────────────────────────────────────────────────────

@mcp.tool()
def deepseek_mode(enabled: bool) -> str:
    """
    Enable or disable DeepSeek economy mode globally.
    When disabled, deepseek() and deepseek_file() refuse all tasks
    so Claude handles everything itself.

    enabled=True  → DeepSeek economy mode ON
    enabled=False → DeepSeek economy mode OFF (Claude does everything)
    """
    _set_mode(enabled)
    status = "ON ✓" if enabled else "OFF ✗"
    return f"DeepSeek economy mode: {status}"


@mcp.tool()
def deepseek_status() -> str:
    """
    Check whether DeepSeek economy mode is currently enabled or disabled.
    Call this when the user asks about the current mode.
    """
    enabled = _get_mode()
    if enabled:
        return "DeepSeek economy mode: ON — DeepSeek handles token-heavy tasks automatically."
    else:
        return "DeepSeek economy mode: OFF — Claude handles all tasks directly."


# ── Core tools ─────────────────────────────────────────────────────────────────

@mcp.tool()
def deepseek(prompt: str, task_type: str = "draft") -> str:
    """
    Send a task to DeepSeek V4 Pro. Use for token-heavy tasks
    where Claude should not process the raw input directly.

    task_type options:
      summarize - condense large texts into short summaries
      extract   - pull structured data from unstructured text
      filter    - select relevant items from large lists or logs
      translate - translate text to a target language
      format    - convert between formats (JSON, Markdown, CSV, etc.)
      codegen   - generate boilerplate or template code
      draft     - write a first draft (email, description, etc.)
    """
    if not _get_mode():
        return "DEEPSEEK_DISABLED: economy mode is OFF. Claude should handle this task directly."
    config = TASK_CONFIG.get(task_type, TASK_CONFIG["draft"])
    return _call_deepseek(config["system"], prompt)


@mcp.tool()
def deepseek_file(path: str, task: str, task_type: str = "summarize") -> str:
    """
    Read a file (PDF, DOCX, TXT, MD, CSV, JSON, XML, HTML) directly and process
    with DeepSeek V4 Pro. The file content bypasses Claude's context entirely —
    Claude sees only the file path, saving input tokens on large documents.

    path      - absolute path to the file
    task      - instruction for DeepSeek, e.g.:
                  "summarize in Russian"
                  "translate to English"
                  "extract all named entities"
                  "list the main conclusions"
    task_type - summarize | extract | translate | filter | format | draft
    """
    if not _get_mode():
        return "DEEPSEEK_DISABLED: economy mode is OFF. Claude should handle this task directly."
    text = _read_file(path)
    if not text.strip():
        return "Error: file is empty or could not be parsed."
    config = TASK_CONFIG.get(task_type, TASK_CONFIG["summarize"])
    return _call_deepseek(config["system"], f"Task: {task}\n\n---\n\n{text}")


@mcp.tool()
def deepseek_reason(problem: str) -> str:
    """
    Send a complex reasoning task to DeepSeek R1 (deepseek-reasoner).
    Use for math problems, algorithm design, formal proofs, or debugging
    isolated code where step-by-step reasoning is needed.
    Returns the final answer after internal chain-of-thought.
    """
    if not _get_mode():
        return "DEEPSEEK_DISABLED: economy mode is OFF. Claude should handle this task directly."
    response = client.chat.completions.create(
        model="deepseek-reasoner",
        messages=[{"role": "user", "content": problem}],
    )
    return response.choices[0].message.content


if __name__ == "__main__":
    mcp.run()
