import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse
import httpx

TIMEOUT = 8.0
MAX_BYTES = 2_000_000
MAX_REDIRECTS = 5
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:160.0) Gecko/20100101 Firefox/160.0",
    "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
}


# TO BE DONE LATER