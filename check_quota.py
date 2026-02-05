#!/usr/bin/env python3
import argparse
import json
import platform
import re
import ssl
import subprocess
import sys
from datetime import datetime, timezone
from http.client import HTTPSConnection, HTTPConnection
import socket


def run_cmd(cmd):
    result = subprocess.run(
        cmd,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return result.stdout, result.stderr, result.returncode


USE_COLOR = sys.stdout.isatty()
COLOR_RESET = "\033[0m" if USE_COLOR else ""
COLOR_DIM = "\033[2m" if USE_COLOR else ""
COLOR_BOLD = "\033[1m" if USE_COLOR else ""
COLOR_GREEN = "\033[32m" if USE_COLOR else ""
COLOR_YELLOW = "\033[33m" if USE_COLOR else ""
COLOR_RED = "\033[31m" if USE_COLOR else ""
COLOR_CYAN = "\033[36m" if USE_COLOR else ""


def is_antigravity_process(cmdline):
    if re.search(r"--app_data_dir\s+antigravity\b", cmdline, re.I):
        return True
    lower = cmdline.lower()
    return ("\\antigravity\\" in lower) or ("/antigravity/" in lower)


def get_process_info():
    system = platform.system()
    machine = platform.machine()
    
    if system == "Linux":
        process_name = (
            "language_server_linux_arm" if machine == "arm64" else
            "language_server_linux_x64"
        )
        cmd = f"pgrep -af {process_name}"
    elif system == "Darwin":  # macOS
        process_name = (
            "language_server_macos_arm" if machine == "arm64" else
            "language_server_macos_x64"
        )
        cmd = f"pgrep -lf {process_name}"
    else:
        return None
    
    stdout, stderr, code = run_cmd(cmd)
    for line in stdout.splitlines():
        if "--extension_server_port" in line:
            parts = line.strip().split()
            pid = int(parts[0])
            cmdline = line[len(parts[0]):].strip()
            port_match = re.search(r"--extension_server_port[=\s]+(\d+)", cmdline)
            token_match = re.search(r"--csrf_token[=\s]+([a-zA-Z0-9\-]+)", cmdline)
            return {
                "pid": pid,
                "extension_port": int(port_match.group(1)) if port_match else 0,
                "csrf_token": token_match.group(1) if token_match else "",
            }
    return None


def get_listening_ports_unix(pid):
    ports = set()
    system = platform.system()

    if system == "Darwin":
        lsof_cmd = f"lsof -nP -a -iTCP -sTCP:LISTEN -p {pid} 2>/dev/null"
        stdout, stderr, code = run_cmd(lsof_cmd)
        lsof_regex = re.compile(r"^\S+\s+%d\s+.*?TCP\s+(?:\*|[\d.]+|\[[\da-f:]+\]):(\d+)\s+\(LISTEN\)" % pid, re.I | re.M)
        for m in lsof_regex.finditer(stdout):
            ports.add(int(m.group(1)))
    else:
        ss_cmd = f"ss -tlnp 2>/dev/null | grep \"pid={pid}\""
        stdout, stderr, code = run_cmd(ss_cmd)
        ss_regex = re.compile(r"LISTEN\s+\d+\s+\d+\s+(?:\*|[\d.]+|\[[\da-f:]*\]):(\d+).*?pid=%d" % pid, re.I)
        for m in ss_regex.finditer(stdout):
            ports.add(int(m.group(1)))

        if not ports:
            lsof_cmd = f"lsof -nP -a -iTCP -sTCP:LISTEN -p {pid} 2>/dev/null"
            stdout, stderr, code = run_cmd(lsof_cmd)
            lsof_regex = re.compile(r"^\S+\s+%d\s+.*?(?:TCP|UDP)\s+(?:\*|[\d.]+|\[[\da-f:]+\]):(\d+)\s+\(LISTEN\)" % pid, re.I | re.M)
            for m in lsof_regex.finditer(stdout):
                ports.add(int(m.group(1)))

    return sorted(ports)


def parse_os_release():
    data = {}
    try:
        with open("/etc/os-release", "r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                data[key] = value.strip().strip('"')
    except OSError:
        return {}
    return data


def is_supported_os():
    system = platform.system()
    if system == "Darwin":
        return True
    if sys.platform == "linux":
        os_release = parse_os_release()
        distro_id = os_release.get("ID", "").lower()
        id_like = os_release.get("ID_LIKE", "").lower()
        if distro_id in {"debian", "kali"}:
            return True
        return "debian" in id_like.split()
    return False


def request_json(port, path, token, body, use_https=True):
    data = json.dumps(body).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Content-Length": str(len(data)),
        "Connect-Protocol-Version": "1",
        "X-Codeium-Csrf-Token": token,
    }

    if use_https:
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        conn = HTTPSConnection("127.0.0.1", port, context=context, timeout=5)
    else:
        conn = HTTPConnection("127.0.0.1", port, timeout=5)

    try:
        conn.request("POST", path, body=data, headers=headers)
        resp = conn.getresponse()
        resp_body = resp.read().decode("utf-8", errors="replace")
        return resp.status, resp_body
    finally:
        conn.close()


def find_working_port(ports, token):
    for port in ports:
        for use_https in (True, False):
            try:
                status, body = request_json(
                    port,
                    "/exa.language_server_pb.LanguageServerService/GetUnleashData",
                    token,
                    {"wrapper_data": {}},
                    use_https=use_https,
                )
            except (ssl.SSLError, OSError, socket.error):
                continue
            if status == 200:
                try:
                    json.loads(body)
                    return port, use_https
                except Exception:
                    pass
    return None, None


def format_duration(delta):
    total_seconds = int(delta.total_seconds())
    if total_seconds <= 0:
        return "Ready"
    mins = total_seconds // 60
    hours = mins // 60
    days = hours // 24
    mins = mins % 60
    hours = hours % 24
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if mins or not parts:
        parts.append(f"{mins}m")
    return " ".join(parts)


def parse_reset_time(reset_time):
    if not reset_time:
        return None
    try:
        if reset_time.endswith("Z"):
            reset_time = reset_time[:-1] + "+00:00"
        return datetime.fromisoformat(reset_time)
    except ValueError:
        return None


def format_number(num):
    """Format number with thousands separators."""
    if num is None:
        return "N/A"
    return f"{int(num):,}"


def print_quota_summary(data, debug=False):
    if debug:
        print(f"{COLOR_BOLD}=== DEBUG: Full API Response ==={COLOR_RESET}")
        print(json.dumps(data, indent=2))
        print(f"{COLOR_BOLD}=== END DEBUG ==={COLOR_RESET}\n")
    
    user = data.get("userStatus", {})
    plan_status = user.get("planStatus", {})
    plan_info = plan_status.get("planInfo", {})

    plan_name = plan_info.get("planName", "Unknown")
    tier = plan_info.get("teamsTier", "Unknown")
    
    prompt_available = plan_status.get("availablePromptCredits")
    flow_available = plan_status.get("availableFlowCredits")
    monthly_prompt = plan_info.get("monthlyPromptCredits")
    monthly_flow = plan_info.get("monthlyFlowCredits")

    print(f"{COLOR_BOLD}Plan:{COLOR_RESET} {plan_name} ({tier})")
    print("")
    print(f"{COLOR_BOLD}Monthly Credits:{COLOR_RESET}")
    
    if prompt_available is not None and monthly_prompt is not None:
        prompt_pct = (prompt_available / monthly_prompt * 100) if monthly_prompt > 0 else 0
        if prompt_pct <= 10:
            color = COLOR_RED
        elif prompt_pct < 30:
            color = COLOR_YELLOW
        else:
            color = COLOR_GREEN
        print(f"  {COLOR_CYAN}Prompt:{COLOR_RESET} {color}{format_number(prompt_available)}{COLOR_RESET} / {format_number(monthly_prompt)} ({color}{prompt_pct:.1f}%{COLOR_RESET})")
    elif prompt_available is not None:
        print(f"  {COLOR_CYAN}Prompt:{COLOR_RESET} {format_number(prompt_available)}")
    
    if flow_available is not None and monthly_flow is not None:
        flow_pct = (flow_available / monthly_flow * 100) if monthly_flow > 0 else 0
        if flow_pct <= 10:
            color = COLOR_RED
        elif flow_pct < 30:
            color = COLOR_YELLOW
        else:
            color = COLOR_GREEN
        print(f"  {COLOR_CYAN}Flow:{COLOR_RESET} {color}{format_number(flow_available)}{COLOR_RESET} / {format_number(monthly_flow)} ({color}{flow_pct:.1f}%{COLOR_RESET})")
    elif flow_available is not None:
        print(f"  {COLOR_CYAN}Flow:{COLOR_RESET} {format_number(flow_available)}")

    models = user.get("cascadeModelConfigData", {}).get("clientModelConfigs", [])
    rows = []
    for model in models:
        quota = model.get("quotaInfo") or {}
        remaining_fraction = quota.get("remainingFraction")
        if remaining_fraction is None:
            continue
        
        label = model.get("label", "Unknown")
        model_id = (model.get("modelOrAlias") or {}).get("model", "unknown")
        
        remaining_tokens = quota.get("remainingTokens")
        total_tokens = quota.get("totalTokens") or quota.get("limit")
        
        reset_time = parse_reset_time(quota.get("resetTime"))
        if reset_time is not None:
            now = datetime.now(timezone.utc)
            delta = reset_time - now
            reset_desc = f"{format_duration(delta)} ({reset_time.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')})"
        else:
            reset_desc = "Unknown"
        
        rows.append((label, model_id, remaining_fraction * 100.0, reset_desc, remaining_tokens, total_tokens))

    if not rows:
        print("\nNo model quota info found.")
        return

    rows.sort(key=lambda r: r[0].lower())
    label_w = max(len("Model"), max(len(r[0]) for r in rows))
    id_w = max(len("Model ID"), max(len(r[1]) for r in rows))
    
    has_tokens = any(r[4] is not None or r[5] is not None for r in rows)
    
    print("")
    print(f"{COLOR_BOLD}Model Quotas (Reset every ~5 hours):{COLOR_RESET}")
    if has_tokens:
        print(f"{COLOR_BOLD}{'Model':<{label_w}}  {'Model ID':<{id_w}}  {'Remaining':>9}  {'Tokens':>20}  Reset{COLOR_RESET}")
        print(f"{COLOR_DIM}{'-' * label_w}  {'-' * id_w}  {'-' * 9}  {'-' * 20}  {'-' * 5}{COLOR_RESET}")
    else:
        print(f"{COLOR_BOLD}{'Model':<{label_w}}  {'Model ID':<{id_w}}  {'Remaining':>9}  Reset{COLOR_RESET}")
        print(f"{COLOR_DIM}{'-' * label_w}  {'-' * id_w}  {'-' * 9}  {'-' * 5}{COLOR_RESET}")
    
    for label, model_id, remaining_pct, reset_desc, remaining_tokens, total_tokens in rows:
        if remaining_pct <= 0:
            color = COLOR_RED
        elif remaining_pct < 20:
            color = COLOR_YELLOW
        else:
            color = COLOR_GREEN
        
        remaining_str = f"{color}{remaining_pct:>8.1f}%{COLOR_RESET}"
        reset_str = f"{COLOR_DIM}{reset_desc}{COLOR_RESET}"
        
        if has_tokens:
            if remaining_tokens is not None and total_tokens is not None:
                tokens_str = f"{format_number(remaining_tokens):>9} / {format_number(total_tokens):<9}"
            elif total_tokens is not None:
                tokens_str = f"{'N/A':>9} / {format_number(total_tokens):<9}"
            else:
                tokens_str = f"{'N/A':>20}"
            print(f"{label:<{label_w}}  {model_id:<{id_w}}  {remaining_str}  {tokens_str}  {reset_str}")
        else:
            print(f"{label:<{label_w}}  {model_id:<{id_w}}  {remaining_str}  {reset_str}")


def get_quota_data():
    """
    Fetch quota data from Antigravity language server.
    Returns a dictionary with quota information or None if error.
    
    Returns:
        dict: {
            'success': bool,
            'error': str (if success=False),
            'data': dict (raw API response if success=True),
            'plan_name': str,
            'tier': str,
            'prompt_available': int,
            'prompt_total': int,
            'flow_available': int,
            'flow_total': int,
            'models': list of {
                'label': str,
                'model_id': str,
                'remaining_pct': float,
                'reset_time': datetime or None,
                'reset_desc': str
            }
        }
    """
    if not is_supported_os():
        return {
            'success': False,
            'error': 'Unsupported OS: this script only supports macOS, Debian and Kali Linux.'
        }

    info = get_process_info()
    if not info:
        return {
            'success': False,
            'error': 'Could not find language_server process or csrf token.'
        }

    token = info.get("csrf_token", "")
    if not token:
        return {
            'success': False,
            'error': 'No CSRF token found in process command line.'
        }

    ports = get_listening_ports_unix(info["pid"])
    if not ports:
        return {
            'success': False,
            'error': 'No listening ports found for the language_server process.'
        }

    port, use_https = find_working_port(ports, token)
    if not port:
        return {
            'success': False,
            'error': 'No working port responded to GetUnleashData.'
        }

    try:
        status, body = request_json(
            port,
            "/exa.language_server_pb.LanguageServerService/GetUserStatus",
            token,
            {"metadata": {"ideName": "antigravity", "extensionName": "antigravity", "locale": "en"}},
            use_https=use_https,
        )

        if status != 200:
            return {
                'success': False,
                'error': f'GetUserStatus failed: HTTP {status}'
            }

        data = json.loads(body)
        
        user = data.get("userStatus", {})
        plan_status = user.get("planStatus", {})
        plan_info = plan_status.get("planInfo", {})
        
        plan_name = plan_info.get("planName", "Unknown")
        tier = plan_info.get("teamsTier", "Unknown")
        prompt_available = plan_status.get("availablePromptCredits", 0)
        flow_available = plan_status.get("availableFlowCredits", 0)
        monthly_prompt = plan_info.get("monthlyPromptCredits", 0)
        monthly_flow = plan_info.get("monthlyFlowCredits", 0)
        
        models = []
        model_configs = user.get("cascadeModelConfigData", {}).get("clientModelConfigs", [])
        for model in model_configs:
            quota = model.get("quotaInfo") or {}
            remaining_fraction = quota.get("remainingFraction")
            if remaining_fraction is None:
                remaining_fraction = 0.0

            
            label = model.get("label", "Unknown")
            model_id = (model.get("modelOrAlias") or {}).get("model", "unknown")
            reset_time = parse_reset_time(quota.get("resetTime"))
            
            if reset_time is not None:
                now = datetime.now(timezone.utc)
                delta = reset_time - now
                reset_desc = f"{format_duration(delta)} ({reset_time.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')})"
            else:
                reset_desc = "Unknown"
            
            models.append({
                'label': label,
                'model_id': model_id,
                'remaining_pct': remaining_fraction * 100.0,
                'reset_time': reset_time,
                'reset_desc': reset_desc
            })
        
        return {
            'success': True,
            'data': data,
            'plan_name': plan_name,
            'tier': tier,
            'prompt_available': prompt_available,
            'prompt_total': monthly_prompt,
            'flow_available': flow_available,
            'flow_total': monthly_flow,
            'models': sorted(models, key=lambda m: m['label'].lower())
        }
        
    except Exception as e:
        return {
            'success': False,
            'error': f'Error fetching quota data: {str(e)}'
        }


def main():
    parser = argparse.ArgumentParser(
        description="Check Antigravity quota and model usage",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Print full API response for debugging"
    )
    args = parser.parse_args()
    
    result = get_quota_data()
    
    if not result['success']:
        print(result['error'])
        sys.exit(1)
    
    print_quota_summary(result['data'], debug=args.debug)


if __name__ == "__main__":
    main()