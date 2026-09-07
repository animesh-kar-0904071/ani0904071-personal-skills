#!/usr/bin/env python3
"""
Parse multiple Google Cloud Console log URLs and generate gcloud commands.

Usage:
    python parse_url.py "URL1" "URL2" "URL3"
    python parse_url.py "URL1" "URL2" --execute
    python parse_url.py "URL1" "URL2" --execute --limit 200
    python parse_url.py "URL1" --execute --output-dir /tmp/logs
"""

import urllib.parse
import re
import sys
import subprocess
import json
import os
from datetime import datetime, timedelta
from typing import Optional, Tuple, List


def parse_duration(duration_str: str, cursor_ts: Optional[str] = None) -> Tuple[str, str]:
    """Convert ISO 8601 duration to timestamp range."""
    if cursor_ts:
        ts = cursor_ts.replace('Z', '+00:00')
        if '.' in ts:
            parts = ts.split('.')
            frac_and_tz = parts[1]
            if '+' in frac_and_tz:
                frac, tz = frac_and_tz.split('+')
                frac = frac[:6]
                ts = f"{parts[0]}.{frac}+{tz}"
            elif '-' in frac_and_tz:
                frac, tz = frac_and_tz.rsplit('-', 1)
                frac = frac[:6]
                ts = f"{parts[0]}.{frac}-{tz}"
        base = datetime.fromisoformat(ts)
    else:
        base = datetime.utcnow()
    
    match = re.match(r'P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', duration_str)
    if match:
        days = int(match.group(1) or 0)
        hours = int(match.group(2) or 0)
        minutes = int(match.group(3) or 0)
        seconds = int(match.group(4) or 0)
        delta = timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)
        
        start = base - delta
        end = base
        return start.strftime('%Y-%m-%dT%H:%M:%SZ'), end.strftime('%Y-%m-%dT%H:%M:%SZ')
    
    return None, None


def parse_gconsole_url(url: str) -> dict:
    """Parse a Google Cloud Console logs URL into components."""
    result = {
        'project': None,
        'query': None,
        'duration': 'PT1H',
        'cursor_timestamp': None,
        'start_time': None,
        'end_time': None,
        'url': url,
    }
    
    project_match = re.search(r'\?project=([^&]+)', url)
    if project_match:
        result['project'] = project_match.group(1)
    
    query_match = re.search(r';query=([^;]+)', url)
    if query_match:
        result['query'] = urllib.parse.unquote(query_match.group(1))
    
    duration_match = re.search(r';duration=([^;?]+)', url)
    if duration_match:
        result['duration'] = duration_match.group(1)
    
    cursor_match = re.search(r';cursorTimestamp=([^;?]+)', url)
    if cursor_match:
        result['cursor_timestamp'] = cursor_match.group(1)
    
    start, end = parse_duration(result['duration'], result['cursor_timestamp'])
    result['start_time'] = start
    result['end_time'] = end
    
    return result


def build_gcloud_command(parsed: dict, limit: int = 100, format_type: str = "json") -> str:
    """Build a gcloud logging read command from parsed URL components."""
    query = parsed['query']
    
    if parsed['start_time'] and parsed['end_time']:
        query += f'\ntimestamp>="{parsed["start_time"]}"'
        query += f'\ntimestamp<="{parsed["end_time"]}"'
    
    cmd = f'''gcloud logging read '{query}' \\
  --project={parsed['project']} \\
  --limit={limit} \\
  --format="{format_type}"'''
    
    return cmd


def execute_query(parsed: dict, limit: int = 100) -> Tuple[bool, str]:
    """Execute gcloud logging read and return (success, output/error)."""
    query = parsed['query']
    if parsed['start_time'] and parsed['end_time']:
        query += f'\ntimestamp>="{parsed["start_time"]}"'
        query += f'\ntimestamp<="{parsed["end_time"]}"'
    
    result = subprocess.run(
        ['gcloud', 'logging', 'read', query,
         f'--project={parsed["project"]}',
         f'--limit={limit}',
         '--format=json'],
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        return False, result.stderr
    
    return True, result.stdout


def extract_urls(args: List[str]) -> List[str]:
    """Extract URLs from arguments (anything starting with http)."""
    urls = []
    for arg in args:
        if arg.startswith('http'):
            urls.append(arg)
    return urls


def print_summary(all_parsed: List[dict]):
    """Print a summary of all parsed URLs."""
    print("\n" + "=" * 60, file=sys.stderr)
    print("SUMMARY", file=sys.stderr)
    print("=" * 60, file=sys.stderr)
    
    for i, parsed in enumerate(all_parsed, 1):
        namespace = "unknown"
        if parsed['query']:
            ns_match = re.search(r'namespace_name="([^"]+)"', parsed['query'])
            if ns_match:
                namespace = ns_match.group(1)
        
        print(f"\n[{i}] Project: {parsed['project']}, Namespace: {namespace}", file=sys.stderr)
        print(f"    Time: {parsed['start_time']} to {parsed['end_time']}", file=sys.stderr)
        print(f"    Duration: {parsed['duration']}", file=sys.stderr)


def main():
    if len(sys.argv) < 2:
        print("Usage: python parse_url.py <url1> [url2] [url3] [--execute] [--limit N] [--output-dir DIR]", file=sys.stderr)
        print("\nExamples:", file=sys.stderr)
        print('  python parse_url.py "URL1" "URL2"           # Parse and show commands', file=sys.stderr)
        print('  python parse_url.py "URL1" "URL2" --execute # Fetch logs to files', file=sys.stderr)
        print('  python parse_url.py "URL1" --limit 200      # Increase limit', file=sys.stderr)
        sys.exit(1)
    
    urls = extract_urls(sys.argv[1:])
    if not urls:
        print("Error: No valid URLs provided", file=sys.stderr)
        sys.exit(1)
    
    execute = '--execute' in sys.argv
    
    limit = 100
    if '--limit' in sys.argv:
        limit_idx = sys.argv.index('--limit')
        if limit_idx + 1 < len(sys.argv):
            try:
                limit = int(sys.argv[limit_idx + 1])
            except ValueError:
                pass
    
    output_dir = '.'
    if '--output-dir' in sys.argv:
        dir_idx = sys.argv.index('--output-dir')
        if dir_idx + 1 < len(sys.argv):
            output_dir = sys.argv[dir_idx + 1]
            os.makedirs(output_dir, exist_ok=True)
    
    all_parsed = []
    
    print(f"\nParsing {len(urls)} URL(s)...\n", file=sys.stderr)
    
    for i, url in enumerate(urls, 1):
        print("=" * 60, file=sys.stderr)
        print(f"URL [{i}/{len(urls)}]", file=sys.stderr)
        print("=" * 60, file=sys.stderr)
        
        parsed = parse_gconsole_url(url)
        all_parsed.append(parsed)
        
        print(f"Project: {parsed['project']}", file=sys.stderr)
        print(f"Duration: {parsed['duration']}", file=sys.stderr)
        print(f"Cursor: {parsed['cursor_timestamp']}", file=sys.stderr)
        print(f"Time range: {parsed['start_time']} to {parsed['end_time']}", file=sys.stderr)
        print(f"\nQuery:\n{parsed['query']}", file=sys.stderr)
        print("", file=sys.stderr)
        
        if execute:
            output_file = os.path.join(output_dir, f"logs_{i}.json")
            print(f"Fetching logs to {output_file}...", file=sys.stderr)
            
            success, output = execute_query(parsed, limit=limit)
            
            if not success:
                print(f"Error: {output}", file=sys.stderr)
                continue
            
            with open(output_file, 'w') as f:
                f.write(output)
            
            try:
                logs = json.loads(output)
                print(f"Fetched {len(logs)} log entries", file=sys.stderr)
                
                severities = {}
                for log in logs:
                    sev = log.get('severity', 'UNKNOWN')
                    severities[sev] = severities.get(sev, 0) + 1
                
                if severities:
                    print(f"Severities: {dict(sorted(severities.items()))}", file=sys.stderr)
            except json.JSONDecodeError:
                print("Could not parse response as JSON", file=sys.stderr)
        else:
            cmd = build_gcloud_command(parsed, limit=limit)
            print(f"Command:\n{cmd}\n", file=sys.stderr)
    
    print_summary(all_parsed)
    
    if execute:
        print(f"\nLogs saved to: {output_dir}/logs_*.json", file=sys.stderr)
        print("\nQuick analysis commands:", file=sys.stderr)
        print(f'  # Count by severity', file=sys.stderr)
        print(f'  for f in {output_dir}/logs_*.json; do echo "=== $f ===" && cat "$f" | jq -r \'.[].severity\' | sort | uniq -c; done', file=sys.stderr)
        print(f'  # Show errors', file=sys.stderr)
        print(f'  cat {output_dir}/logs_*.json | jq -s \'flatten | .[] | select(.severity == "ERROR")\'', file=sys.stderr)


if __name__ == '__main__':
    main()
