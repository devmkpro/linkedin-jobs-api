"""
BrowserProxy — faz requests para a Voyager API do LinkedIn usando o Chrome
já autenticado como proxy, via CDP (Chrome DevTools Protocol).

Quando o li_at do .env expira, este módulo usa o browser aberto para
executar as requests com as credenciais ativas da sessão do usuário.

Requer: Chrome rodando com --remote-debugging-port=9222
Ou: extensão Claude in Chrome ativa com o LinkedIn aberto.
"""

import asyncio
import json
import httpx
from typing import Optional


CDP_URL = "http://localhost:9222"


async def _get_linkedin_tab_ws() -> Optional[str]:
    """Encontra o websocket URL de uma aba do LinkedIn no CDP."""
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(f"{CDP_URL}/json")
            tabs = r.json()
        for tab in tabs:
            url = tab.get("url", "")
            if "linkedin.com" in url and tab.get("webSocketDebuggerUrl"):
                return tab["webSocketDebuggerUrl"]
    except Exception:
        pass
    return None


async def browser_fetch_json(url: str) -> dict:
    """
    Executa um fetch autenticado no Chrome via CDP e retorna o JSON.
    O browser usa as credenciais da sessão ativa — não precisa de cookies no .env.
    """
    import websockets

    ws_url = await _get_linkedin_tab_ws()
    if not ws_url:
        raise RuntimeError("Nenhuma aba do LinkedIn encontrada no Chrome (porta 9222).")

    # Escapa a URL para uso em JS
    safe_url = url.replace("'", "\\'")

    # Script JS que faz o fetch com credentials: include
    js_script = f"""
(async () => {{
  const csrfRaw = document.cookie.match(/JSESSIONID=([^;]+)/)?.[1] || '';
  const csrf = decodeURIComponent(csrfRaw).replace(/"/g, '');
  const r = await fetch('{safe_url}', {{
    credentials: 'include',
    headers: {{
      'Accept': 'application/vnd.linkedin.normalized+json+2.1',
      'X-RestLi-Protocol-Version': '2.0.0',
      'Csrf-Token': csrf,
      'X-Li-Lang': 'pt_BR',
    }}
  }});
  const text = await r.text();
  return JSON.stringify({{ status: r.status, body: text }});
}})()
"""

    async with websockets.connect(ws_url) as ws:
        msg_id = 1
        payload = {
            "id": msg_id,
            "method": "Runtime.evaluate",
            "params": {
                "expression": js_script,
                "awaitPromise": True,
                "returnByValue": True,
            },
        }
        await ws.send(json.dumps(payload))

        # Aguarda resposta
        while True:
            raw = await asyncio.wait_for(ws.recv(), timeout=30)
            result = json.loads(raw)
            if result.get("id") == msg_id:
                break

    value = result.get("result", {}).get("result", {}).get("value")
    if not value:
        raise RuntimeError(f"CDP não retornou valor. Result: {result}")

    parsed = json.loads(value)
    if parsed["status"] not in (200, 201):
        raise RuntimeError(f"LinkedIn retornou status {parsed['status']} via browser proxy.")

    return json.loads(parsed["body"])
