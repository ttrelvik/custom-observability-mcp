from mcp.server.fastmcp import FastMCP
import requests
import json
from datetime import datetime, timedelta

# Initialize
mcp = FastMCP("Midna Observability Detective")

# Internal Docker DNS names from your stack
PROM_URL = "http://prometheus:9090"
LOKI_URL = "http://loki:3100"
ALERT_URL = "http://alertmanager:9093"

@mcp.tool()
def query_prometheus(promql: str) -> str:
    """Runs a PromQL query and returns the results. 
    Useful for checking CPU, RAM, or custom metrics like 'mailmon_stuck_tests'."""
    try:
        response = requests.get(f"{PROM_URL}/api/v1/query", params={'query': promql})
        data = response.json()
        
        if data['status'] != 'success':
            return f"Error: {data.get('error', 'Unknown error')}"
            
        results = data['data']['result']
        if not results:
            return "No data found for that query."
            
        # Format for readability
        summary = []
        for r in results:
            metric = r['metric']
            value = r['value'][1] # [timestamp, value]
            # Create a readable name from labels
            name = metric.get('__name__', 'metric')
            labels = ", ".join([f"{k}={v}" for k,v in metric.items() if k != '__name__'])
            summary.append(f"{name}{{{labels}}} = {value}")
            
        return "\n".join(summary)
    except Exception as e:
        return f"Connection failed: {e}"

@mcp.tool()
def list_active_alerts() -> str:
    """Lists all currently firing alerts from Alertmanager."""
    try:
        response = requests.get(f"{ALERT_URL}/api/v2/alerts")
        alerts = response.json()
        
        if not alerts:
            return "✅ No active alerts."
            
        report = []
        for a in alerts:
            labels = a['labels']
            annotations = a['annotations']
            start_time = a['startsAt']
            report.append(f"🔥 [{labels.get('severity', 'unknown').upper()}] {labels.get('alertname')}")
            report.append(f"   Summary: {annotations.get('summary')}")
            report.append(f"   Started: {start_time}")
            report.append("---")
            
        return "\n".join(report)
    except Exception as e:
        return f"Error contacting Alertmanager: {e}"

@mcp.tool()
def query_loki_logs(query: str, limit: int = 20) -> str:
    """Runs a LogQL query to fetch logs. 
    Example: '{job=\"traefik\"} |= \"404\"' """
    try:
        # Loki query_range API
        params = {
            'query': query,
            'limit': limit,
            'start': (datetime.now() - timedelta(hours=1)).isoformat() + "Z" # Look back 1 hour
        }
        response = requests.get(f"{LOKI_URL}/loki/api/v1/query_range", params=params)
        
        if response.status_code != 200:
            return f"Loki Error: {response.text}"
            
        data = response.json()
        streams = data.get('data', {}).get('result', [])
        
        if not streams:
            return "No logs found."
            
        logs = []
        for stream in streams:
            # stream['values'] is a list of [timestamp, log_line]
            for entry in stream['values']:
                logs.append(f"{entry[0]}: {entry[1]}")
                
        return "\n".join(logs)
    except Exception as e:
        return f"Error contacting Loki: {e}"

if __name__ == "__main__":
    mcp.run()