#!/usr/bin/env python3
"""
Fetch complete Jira issue context including attachments, comments, and linked content.

Requires environment variables:
  ATLASSIAN_EMAIL - Your Atlassian account email
  ATLASSIAN_API_TOKEN - API token from https://id.atlassian.com/manage-profile/security/api-tokens
  ATLASSIAN_DOMAIN - Your Atlassian domain for browse URLs (e.g., 'vendasta')
"""

import argparse
import base64
import json
import os
import re
import shutil
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, unquote


# Content types we want to download
DOWNLOADABLE_CONTENT_TYPES = {
    # Documents
    'application/pdf': '.pdf',
    'application/msword': '.doc',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': '.docx',
    'application/vnd.ms-excel': '.xls',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': '.xlsx',
    'application/vnd.ms-powerpoint': '.ppt',
    'application/vnd.openxmlformats-officedocument.presentationml.presentation': '.pptx',
    'text/csv': '.csv',
    'application/rtf': '.rtf',
    # Images
    'image/png': '.png',
    'image/jpeg': '.jpg',
    'image/gif': '.gif',
    'image/webp': '.webp',
    'image/svg+xml': '.svg',
    # Archives
    'application/zip': '.zip',
    'application/x-tar': '.tar',
    'application/gzip': '.gz',
}

# File extensions that indicate downloadable content
DOWNLOADABLE_EXTENSIONS = {
    '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
    '.csv', '.rtf', '.txt',
    '.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg', '.bmp',
    '.zip', '.tar', '.gz', '.rar',
}


def get_auth_header():
    """Get Basic auth header from environment variables."""
    email = os.environ.get('ATLASSIAN_EMAIL')
    token = os.environ.get('ATLASSIAN_API_TOKEN')

    if not email or not token:
        print("ERROR: Missing required environment variables.", file=sys.stderr)
        print("Set ATLASSIAN_EMAIL and ATLASSIAN_API_TOKEN", file=sys.stderr)
        print("Get an API token at: https://id.atlassian.com/manage-profile/security/api-tokens", file=sys.stderr)
        sys.exit(1)

    credentials = base64.b64encode(f"{email}:{token}".encode()).decode()
    return f"Basic {credentials}"


def get_domain():
    """Get Atlassian domain from environment."""
    return os.environ.get('ATLASSIAN_DOMAIN', 'vendasta')


def get_base_url():
    """Get base API URL. Uses jira.com format for Vendasta."""
    return f"https://{get_domain()}.jira.com/rest/api/3"


def get_browse_url(issue_key):
    """Get the browse URL for an issue."""
    return f"https://{get_domain()}.jira.com/browse/{issue_key}"


def api_request(url, auth_header):
    """Make an authenticated API request."""
    req = Request(url)
    req.add_header('Authorization', auth_header)
    req.add_header('Accept', 'application/json')

    try:
        with urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode())
    except HTTPError as e:
        print(f"HTTP Error {e.code}: {e.reason}", file=sys.stderr)
        if e.code == 401:
            print("Authentication failed. Check your credentials", file=sys.stderr)
        return None
    except URLError as e:
        print(f"URL Error: {e.reason}", file=sys.stderr)
        return None


def check_url_downloadable(url):
    """
    Check if a URL points to downloadable content.
    Returns (is_downloadable, content_type, suggested_extension) or (False, None, None)
    """
    # First check URL for obvious file extensions
    parsed = urlparse(url)
    path = parsed.path.lower()
    query = parsed.query.lower()

    for ext in DOWNLOADABLE_EXTENSIONS:
        if path.endswith(ext) or f'name={ext}' in query or f'{ext}' in query:
            return True, None, ext

    # Make a HEAD request to check content type
    req = Request(url, method='HEAD')
    req.add_header('User-Agent', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)')

    try:
        with urlopen(req, timeout=10) as response:
            content_type = response.headers.get('Content-Type', '').split(';')[0].strip().lower()

            if content_type in DOWNLOADABLE_CONTENT_TYPES:
                return True, content_type, DOWNLOADABLE_CONTENT_TYPES[content_type]

            # Check for generic binary/octet-stream with file extension hint
            if content_type == 'application/octet-stream':
                # Try to get extension from Content-Disposition
                disp = response.headers.get('Content-Disposition', '')
                ext_match = re.search(r'filename[^;=\n]*=(["\']?)([^"\'\n;]+)\1', disp)
                if ext_match:
                    filename = ext_match.group(2)
                    for ext in DOWNLOADABLE_EXTENSIONS:
                        if filename.lower().endswith(ext):
                            return True, content_type, ext

            return False, content_type, None

    except (HTTPError, URLError, TimeoutError):
        # If HEAD fails, check URL pattern as fallback
        return False, None, None


def download_file(url, dest_path, auth_header=None):
    """Download a file, optionally with authentication."""
    req = Request(url)
    if auth_header:
        req.add_header('Authorization', auth_header)
    req.add_header('User-Agent', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)')

    try:
        with urlopen(req, timeout=60) as response:
            with open(dest_path, 'wb') as f:
                f.write(response.read())
        return True
    except (HTTPError, URLError) as e:
        print(f"  Failed: {e}", file=sys.stderr)
        return False


def get_filename_from_url(url, extension=None):
    """Extract a reasonable filename from a URL."""
    parsed = urlparse(url)

    # Try query params first
    for param in ['name', 'filename', 'file']:
        match = re.search(rf'{param}=([^&]+)', parsed.query)
        if match:
            filename = unquote(match.group(1))
            if extension and not any(filename.lower().endswith(e) for e in DOWNLOADABLE_EXTENSIONS):
                filename += extension
            return filename

    # Try path
    if parsed.path:
        filename = parsed.path.split('/')[-1]
        if filename and filename != '/':
            filename = unquote(filename)
            if extension and not any(filename.lower().endswith(e) for e in DOWNLOADABLE_EXTENSIONS):
                filename += extension
            return filename

    # Generate from domain
    base = parsed.netloc.replace('.', '_')
    return f"{base}{extension or '.bin'}"


def extract_links_from_adf(adf_content):
    """Extract all URLs from Atlassian Document Format content."""
    links = []

    if not adf_content:
        return links

    def find_links(node):
        if isinstance(node, dict):
            marks = node.get('marks', [])
            for mark in marks:
                if mark.get('type') == 'link':
                    href = mark.get('attrs', {}).get('href')
                    if href:
                        links.append(href)
            for child in node.get('content', []):
                find_links(child)
        elif isinstance(node, list):
            for item in node:
                find_links(item)

    find_links(adf_content)
    return links


def parse_issue_key(input_str):
    """Extract issue key from URL or direct input."""
    match = re.search(r'([A-Z]+-\d+)', input_str.upper())
    return match.group(1) if match else input_str.upper()


def format_adf_to_text(adf_content):
    """Convert Atlassian Document Format to plain text."""
    if not adf_content:
        return ""

    def extract_text(node):
        if isinstance(node, str):
            return node
        if isinstance(node, dict):
            if node.get('type') == 'text':
                text = node.get('text', '')
                for mark in node.get('marks', []):
                    if mark.get('type') == 'link':
                        href = mark.get('attrs', {}).get('href', '')
                        if href and href not in text:
                            text = f"{text} ({href})"
                return text
            if node.get('type') == 'hardBreak':
                return '\n'
            if node.get('type') == 'mention':
                return node.get('attrs', {}).get('text', '')
            texts = [extract_text(child) for child in node.get('content', [])]
            result = ''.join(texts)
            if node.get('type') in ('paragraph', 'heading'):
                result += '\n'
            return result
        if isinstance(node, list):
            return ''.join(extract_text(item) for item in node)
        return ''

    return extract_text(adf_content).strip()


def fetch_issue(issue_key, output_dir):
    """Fetch complete issue context and save to output directory."""
    auth_header = get_auth_header()
    base_url = get_base_url()
    browse_url = get_browse_url(issue_key)

    print(f"Fetching issue: {issue_key}")
    print(f"Output: {output_dir}")

    # Clear existing output directory for fresh fetch
    output_path = Path(output_dir)
    if output_path.exists():
        shutil.rmtree(output_path)

    print("-" * 50)

    # Fetch issue details
    issue_url = f"{base_url}/issue/{issue_key}?expand=renderedFields,names,changelog"
    issue_data = api_request(issue_url, auth_header)

    if not issue_data:
        print(f"Failed to fetch issue {issue_key}", file=sys.stderr)
        sys.exit(1)

    fields = issue_data.get('fields', {})

    # Create output directory
    output_path.mkdir(parents=True, exist_ok=True)
    attachments_dir = output_path / 'attachments'
    attachments_dir.mkdir(exist_ok=True)

    external_links = []
    downloaded_files = []
    summary_lines = []

    # Header
    summary_lines.append(f"# {issue_key}: {fields.get('summary', 'No summary')}")
    summary_lines.append("")

    # Issue Details
    summary_lines.append("## Issue Details")
    summary_lines.append(f"- **Type**: {fields.get('issuetype', {}).get('name', 'Unknown')}")
    summary_lines.append(f"- **Status**: {fields.get('status', {}).get('name', 'Unknown')}")
    summary_lines.append(f"- **Priority**: {fields.get('priority', {}).get('name', 'Unknown')}")
    summary_lines.append(f"- **Reporter**: {fields.get('reporter', {}).get('displayName', 'Unknown')}")
    summary_lines.append(f"- **Assignee**: {(fields.get('assignee') or {}).get('displayName', 'Unassigned')}")
    summary_lines.append(f"- **Created**: {fields.get('created', 'Unknown')}")
    summary_lines.append(f"- **Updated**: {fields.get('updated', 'Unknown')}")
    summary_lines.append(f"- **URL**: {browse_url}")

    labels = fields.get('labels', [])
    if labels:
        summary_lines.append(f"- **Labels**: {', '.join(labels)}")
    summary_lines.append("")

    # Description
    summary_lines.append("## Description")
    description = fields.get('description')
    if description:
        summary_lines.append(format_adf_to_text(description))
        external_links.extend(extract_links_from_adf(description))
    else:
        summary_lines.append("*No description provided*")
    summary_lines.append("")

    # Jira Attachments
    attachments = fields.get('attachment', [])
    if attachments:
        summary_lines.append("## Attachments")
        summary_lines.append("")
        for att in attachments:
            filename = att.get('filename', 'unknown')
            content_url = att.get('content')
            mime_type = att.get('mimeType', '')
            size = att.get('size', 0)

            if content_url:
                dest_file = attachments_dir / filename
                print(f"Downloading: {filename} ({size} bytes)")
                if download_file(content_url, dest_file, auth_header):
                    downloaded_files.append(filename)
                    rel_path = f"attachments/{filename}"
                    if mime_type.startswith('image/'):
                        summary_lines.append(f"### {filename}")
                        summary_lines.append(f"![{filename}]({rel_path})")
                    else:
                        summary_lines.append(f"- [{filename}]({rel_path}) ({mime_type})")
                else:
                    summary_lines.append(f"- {filename} (failed to download)")
                summary_lines.append("")

    # Comments
    comments = fields.get('comment', {}).get('comments', [])
    if comments:
        summary_lines.append("## Comments")
        summary_lines.append("")
        for i, comment in enumerate(comments, 1):
            author = comment.get('author', {}).get('displayName', 'Unknown')
            created = comment.get('created', 'Unknown')
            body_adf = comment.get('body')

            if body_adf:
                external_links.extend(extract_links_from_adf(body_adf))

            summary_lines.append(f"### Comment {i} - {author} ({created})")
            summary_lines.append(format_adf_to_text(body_adf))
            summary_lines.append("")

    # Linked Issues
    issue_links = fields.get('issuelinks', [])
    if issue_links:
        summary_lines.append("## Linked Issues")
        summary_lines.append("")
        for link in issue_links:
            if 'outwardIssue' in link:
                linked = link['outwardIssue']
                direction = link.get('type', {}).get('outward', 'relates to')
            elif 'inwardIssue' in link:
                linked = link['inwardIssue']
                direction = link.get('type', {}).get('inward', 'is related to')
            else:
                continue

            linked_key = linked.get('key', 'Unknown')
            linked_summary = linked.get('fields', {}).get('summary', 'No summary')
            linked_status = linked.get('fields', {}).get('status', {}).get('name', 'Unknown')
            summary_lines.append(f"- **{direction}** [{linked_key}]({get_browse_url(linked_key)}): {linked_summary} ({linked_status})")
        summary_lines.append("")

    # Remote Links
    remote_links = api_request(f"{base_url}/issue/{issue_key}/remotelink", auth_header)
    if remote_links:
        summary_lines.append("## External Links")
        summary_lines.append("")
        for link in remote_links:
            obj = link.get('object', {})
            title = obj.get('title', 'Unknown')
            url = obj.get('url', '')
            summary_lines.append(f"- [{title}]({url})")
            external_links.append(url)
        summary_lines.append("")

    # Process external links - download if they're files
    unique_links = list(set(external_links))
    downloadable_links = []

    print(f"\nChecking {len(unique_links)} external links...")
    for url in unique_links:
        # Skip Jira/Atlassian internal links
        if 'jira.com' in url or 'atlassian.net' in url:
            continue
        # Skip GitHub code links (but not releases/downloads)
        if 'github.com' in url and '/blob/' in url:
            continue

        is_downloadable, content_type, extension = check_url_downloadable(url)
        if is_downloadable:
            downloadable_links.append((url, extension))
            print(f"  [DOWNLOAD] {url[:60]}...")
        else:
            print(f"  [SKIP] {url[:60]}... ({content_type or 'web page'})")

    if downloadable_links:
        summary_lines.append("## Downloaded External Files")
        summary_lines.append("")

        for url, extension in downloadable_links:
            filename = get_filename_from_url(url, extension)

            # Avoid duplicates
            counter = 1
            original_filename = filename
            while filename in downloaded_files:
                name, ext = os.path.splitext(original_filename)
                filename = f"{name}_{counter}{ext}"
                counter += 1

            dest_file = attachments_dir / filename
            print(f"Downloading: {filename}")

            if download_file(url, dest_file):
                downloaded_files.append(filename)
                rel_path = f"attachments/{filename}"

                # Check if it's an image
                if any(filename.lower().endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.webp']):
                    summary_lines.append(f"### {filename}")
                    summary_lines.append(f"![{filename}]({rel_path})")
                else:
                    summary_lines.append(f"- [{filename}]({rel_path})")
                summary_lines.append(f"  Source: {url}")
            else:
                summary_lines.append(f"- {filename} (failed)")
                summary_lines.append(f"  Source: {url}")
            summary_lines.append("")

    # Write summary
    summary_file = output_path / 'ISSUE_CONTEXT.md'
    with open(summary_file, 'w') as f:
        f.write('\n'.join(summary_lines))

    # Write raw JSON
    raw_file = output_path / 'raw_issue.json'
    with open(raw_file, 'w') as f:
        json.dump(issue_data, f, indent=2)

    print("-" * 50)
    print(f"Done! {len(downloaded_files)} files downloaded")
    print(f"  Summary: {summary_file}")
    print(f"  Attachments: {attachments_dir}")

    return str(summary_file)


def main():
    parser = argparse.ArgumentParser(
        description='Fetch complete Jira issue context including attachments'
    )
    parser.add_argument('issue', help='Jira issue key or URL')
    parser.add_argument('-o', '--output', help='Output directory', default=None)

    args = parser.parse_args()
    issue_key = parse_issue_key(args.issue)
    output_dir = args.output or f".claude/jira-context/{issue_key}"

    summary_file = fetch_issue(issue_key, output_dir)
    print(f"\nTo view: cat {summary_file}")


if __name__ == '__main__':
    main()
