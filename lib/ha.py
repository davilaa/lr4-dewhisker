"""Optional: register the converted robot with Home Assistant over its REST API."""
import json
import urllib.error
import urllib.request


def add_to_home_assistant(base_url, token, host, port=6053):
    """Start and complete the ESPHome config-flow for `host`. Best-effort."""
    def api(path, data=None, method=None):
        h = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(base_url + path, data=body, headers=h,
                                     method=method or ("POST" if data is not None else "GET"))
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode() or "null")

    st, res = api("/api/config/config_entries/flow",
                  {"handler": "esphome", "show_advanced_options": False})
    if not isinstance(res, dict) or not res.get("flow_id"):
        return False, f"could not start flow: {res}"
    fid = res["flow_id"]
    if res.get("type") == "form":
        st, res = api(f"/api/config/config_entries/flow/{fid}", {"host": host, "port": port})
        for _ in range(3):
            if not isinstance(res, dict) or res.get("type") != "form":
                break
            st, res = api(f"/api/config/config_entries/flow/{fid}", {})
    ok = isinstance(res, dict) and res.get("type") == "create_entry"
    return ok, (res.get("title") if ok else json.dumps(res)[:300])
