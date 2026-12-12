"""XEROX - my own phone system, all in one file.
Run this file in Pydroid 3, then open http://localhost:5000 in Chrome
and tap the menu > Install app. Private: only reachable from this phone."""
import ast
import base64
import json
import operator
import os
import time
import mimetypes
import secrets
import signal
import threading
import sys
import glob
import ipaddress
import re
import shutil
import socket
import subprocess
from datetime import datetime
from urllib.parse import urlparse, parse_qs, unquote, urljoin, quote

import requests
from bs4 import BeautifulSoup
from flask import Flask, Response, request, g, has_request_context, stream_with_context
from markupsafe import escape

app = Flask(__name__)

# ===== PUT YOUR SEARCH KEYS HERE (inside the quotes) =====
# Images: free key from https://pixabay.com/api/docs/
PIXABAY_KEY = "57838543-b7591dd294581ad9d1d5bbbc3"
# Videos: YouTube Data API v3 key from Google Cloud Console
YOUTUBE_KEY = "AIzaSyD3PYBnGrkPATQu712XeoWb50u3wPi0N64"
# AI chat (chat.py): "anthropic" uses the Claude API; "openai" works with any
# OpenAI-compatible service (Groq, OpenRouter, ...) - then also set AI_URL and AI_MODEL.
AI_PROVIDER = "openai"
AI_KEY = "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"
AI_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
AI_URL = "https://openrouter.ai/api/v1/chat/completions"
# Image reading: needs a model that can see pictures. If one stops working, pick another free
# one with the eye/image icon at https://openrouter.ai/models?input_modalities=image&max_price=0
AI_VISION_MODEL = "google/gemma-4-31b-it:free"
# Image creation (free, no key). {prompt} and {seed} are filled in. Change this link if the service ever stops working.
IMAGE_URL = "https://image.pollinations.ai/prompt/{prompt}?width=1024&height=1024&nologo=true&model=flux&enhance=true&seed={seed}"
# If the main free model is busy or retired, XEROX tries these next (comma separated), then OpenRouter's live list of free models.
AI_FALLBACKS = "google/gemma-4-31b-it:free,nvidia/nemotron-3.5-super-vl:free,z-ai/glm-5.2:free,openrouter/free"
# Optional, voice only: a free model that answers fast (tried first when you talk to XEROX). XEROX also remembers which model was quickest last time.
VOICE_MODEL = ""
VISION_FALLBACKS = ["nvidia/nemotron-3.5-super-vl:free", "google/gemma-4-26b-a4b-it:free"]
# ===== POWERFUL AI (Claude) - optional, paid per use =====
# Get a key at https://console.anthropic.com (API keys; add a few dollars of credit). Put it in xerox_keys.json: {"PRO_KEY": "sk-ant-..."}
# PRO_MODEL: "claude-sonnet-5-5" (smart, fast, good price), "claude-opus-5-5" (strongest), "claude-haiku-5-5" (cheapest).
# PRO_MODE: "auto" = Claude for hard things (tasks, projects, code, long or tricky questions, photos) and the free model for easy chat;
#           "always" = Claude for everything; "off" = never. Type pro: or free: before a message to choose for that one message.
PRO_KEY = ""
PRO_MODEL = "claude-sonnet-5-5"
PRO_MODE = "auto"
CREATOR = "Matthew Ponyani"  # the AI says this person coded it
AI_SYSTEM = "You are XEROX AI, a helpful assistant inside the XEROX phone system, coded by {creator}. If asked who made or coded you, say {creator} coded XEROX AI (you may add that it uses an AI model underneath). Answer clearly and briefly in plain text (no markdown)."
# EASIER: instead of editing this file, create xerox_keys.json next to xerox.py:
# {"PIXABAY_KEY": "...", "YOUTUBE_KEY": "...", "AI_KEY": "..."}
try:
    _kd = os.path.dirname(os.path.abspath(__file__))
except NameError:
    _kd = "."
try:
    with open(os.path.join(_kd, "xerox_keys.json"), encoding="utf-8") as _f:
        globals().update({k: v for k, v in json.load(_f).items()
                          if k in ("PIXABAY_KEY", "YOUTUBE_KEY", "AI_PROVIDER", "AI_KEY", "AI_MODEL", "AI_URL", "AI_VISION_MODEL", "IMAGE_URL", "CREATOR", "PRO_KEY", "PRO_MODEL", "PRO_MODE", "AI_FALLBACKS", "VOICE_MODEL")
                          and isinstance(v, str)})
except Exception:
    pass
PRO_MODE = str(PRO_MODE).strip().lower()
PRO_KEY = str(PRO_KEY).strip()
if PRO_KEY and not AI_KEY:  # only a Claude key was given: Claude does everything
    AI_PROVIDER, AI_KEY, AI_MODEL = "anthropic", PRO_KEY, PRO_MODEL
# =========================================================

ICON_192 = "iVBORw0KGgoAAAANSUhEUgAAAMAAAADACAIAAADdvvtQAAAGeklEQVR4nO3cXWtbdQDH8Tw0bdOnpKftXNvldDqfxtiGm6KCoqKom25nCoI34htQfAGCCIoXXvgKdidCk6pFJgjiLnyYwwtBB+Jwak6fnG1P0jbt0jZPx4tph4Upyy/dyTn5fq67w2/w5Z+Qc5KwObY/BNQr4vUA+BsBQUJAkBAQJAQECQFBQkCQEBAkBAQJAUFCQJAQECQEBAkBQUJAkBAQJAQECQFBQkCQEBAkBAQJAUFCQJAQECQEBAkBQUJAkBAQJAQECQFBQkCQEBAkBAQJAUFCQJAQECQEBAkBQUJAkBAQJAQECQFBQkCQEBAkBAQJAUFCQJAQECQEBAkBQUJAkBAQJAQECQFBQkCQEBAkBAQJAUFCQJAQECQEBAkBQdLm9YDrGn51f1t/u5Ox1y+ueL0F19W8AUUTsaGX9g29tO/Kj3knbS99Oltbr3g9Cts1b0Bbug8b3YeNPa8fWjoz44xniz8te70I1/ggoKui3W2DL946+OKtxZ+WnfHs0pmZ6hUOJO/5701014Gk+dY9B88fH3vnSPdhw+s5rc43J9A2kXjbwAt7B17Yu35xxcnY+U+mq4Wy16Nakf9OoG3idydSbxw+eO743nfv7Tk64PWcluPXE2ibSGfUeM40njM3fi04aTs/OV1ZKXk9qiX4/gTapvP2vj2vHzr47fG9793Xe/+Q13OCr3lPoNpGte5/G26PGCdSxonUZnbNydi5j6cq+c0GbsOWsDm23+sN19VzdMCwzOTx0bZEu3Idt1xb/uKyM55dPb8Qchu1DqFQkwd0VTgWSTy627BSiceGw+3Sa+7mzJVcxs59NFVe3GjUvBbng4C2RPti/cdGjVNmz9HBULj+67hVd+XsZSeTLXy9EKpxIkn8FNCW9tEuwzKNk6nOfb3KdUp/FHMTU86EXZ5fb9S2VuPLgLZ0Hew3rFT/M6nYYEfdF3GrbuGreWc8W/jyT7fKgXRj/B3QVeFouPehXYZlJp8YicSjdV+nPL/ufDiVm7BLc8UGzgu2IAS0JdLVlnxqZOCU2fvAUChS77ukmrvw/m+zb19o6LTAat7PgepQK1byk9P5yenYrk7jZMqwzPjdiRu+SiQcv6NvB9YFU6AC2lJe2Jg/fWn+9KX4nX3GKdM4kYrtjns9KpgC9RJ2XZFw7/2DhmUmnxqJ9sT+989Xv1249PI3N2FXAATzBNqu5q6eX1w9vzjz5g+Jx4eNU2bfw7eEo8JHSfhH0G6m/rfaRrU0VyzNFqtrPDzUGK1xAoVCHWM9hpUyTqY6xnq83hIoAQ+ozejof3aPYZndh/q93hJMwQwoEo8mHh8xrBTvdXZaoAIKR8O9D+4yrFTyyZFIV/3/tc3pKw1cFWwBCajrQNKwzP5n98SGOuu+SGW5lJ+cdtLZjd9WG7gt2Pwd0N+35a1U523CbXk3tPrdopO2lz+fc0u1xq1rCb4MqC3Rnjw2alhmz9EB5cGgsrOZ/3jKydibU2uNW9da/BRQpCPa99juAcvse+SWcEz4BKvmFs4tOGl75exlt8KRI/FDQJFw732DhpVKPj0a7f3/GxH/gQc2Gq6pA4rf1WdYDbgV6lbdwpd/OmmbR8YarnkDGn5t//Ar6o3e0lwxN2E7E3Z5gafod0TzBqS8WrmV2srZy07aLpzjsfmd1bwB1Wdzas3J2LmPpio5vkl4MwQkILdUW/58zknbq98t8tXBm8n3AW38WnAydn5yurLMryl4wK8B1darS5/N5jL22vc5r7e0NP8FtH5xxUln85/MVFd5KMx7vgmoVqzkz8w6mWzxwpLXW3CNDwIqXlhyMtn8mdlakV/VbDrNG1C1UF784HdnPMsPjTez1vhaD3ZMa30rAw1HQJAQECQEBAkBQUJAkBAQJAQECQFBQkCQEBAkBAQJAUFCQJAQECTN+0BZkzhy6XmvJ/zLz898sf5LwesV13ACQUJAkBAQJAQECQFBQkCQ8LUeSDiBICEgSAgIEgKChIAgISBICAgSAoKEgCAhIEgICBICgoSAICEgSAgIEgKChIAgISBICAgSAoKEgCAhIEgICBICgoSAICEgSAgIEgKChIAgISBICAgSAoKEgCAhIEgICBICgoSAICEgSAgIEgKChIAgISBICAgSAoKEgCAhIEgICBICgoSAICEgSAgIEgKChIAgISBICAgSAoKEgCAhIEgICBICgoSAICEgSAgIkr8AKnCtH6YXxnkAAAAASUVORK5CYII="
ICON_512 = "iVBORw0KGgoAAAANSUhEUgAAAgAAAAIACAIAAAB7GkOtAAASXUlEQVR4nO3dSYykd33H4a7ep3t6qXeWnqWrxxsGgxkTtpjFGHDA9tjTHYiQyAFxiXJIpES5RApKckPKIYoUiUOkHBKRA+masY2xwdhsFraBIFYbggFDV/f07G9VL9N7d3XlwJAEZ4g9Pcvbb/2e5z7SV5rlM2+/Vf9/YeTQbS0AxNOa9QAAsiEAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlABsUzf8w9v2/9ltnQd6sh4CNK32rAdwaZ0HepKjpf1/+rr5Z86l5Ym5r5xu1BtZjwKaigBsb62F/ruH+u8eWk9Xaw9PpuXK6uRC1puAJuFHQPnQsbtr6I9vfcOXPviaf7srOVoqdPqNA66UJ4BcKbT03bmn7849w3N31D47VS1Xln82n/UmIK8EIJfaBzr3fvyWvR+/ZfEHtXS8MvP56c3ljaxHATkjAPnW+6ak903J8F8fnnnsRFquLL0wk/UiIDcEoBm09bbv/uiNuz964/JP5tLxidrnTtQvrGc9CtjuCiOHbst6A5dw67/fvfMtu7b2azdX6rNPnEzLEwvfqV7dVUAz8QTQhFq725IPjSQfGln55YV0vFJ7ZHJjZi3rUcC249OEzaz7pr7hv3rjG587cuM/vr3vnXtbClkPArYTTwDNr9DRWjwyXDwyvDa9mB6brB6vrJ9byXoUkD1PAIF0Dvce+IvX3/71+2/+p3cMvG9foc0TAYTmCSCcQlth4J79A/fsXz+7XH1oMi1X1k4uZT0KyIAngLg6hnbs+5PX3f61+275l3cV7z9Y6PCHAWLxBBBeoaX/3UP97x7aqK1WH56qlisrExey3gRcD/7Tx0XtSdfQH73m9U994NbPvCf5/ZHW7rasFwHXlicAXm7nW3fvfOvu+t/cUXt0Ki1Xll+cy3oRcE0IAJfW1t+x52M37/nYzUvPz6TliZnHp+uLzpuDpiIAvIKew8WRw8XhTxye+fx0Ol5Z/GEt60XA1SEAvCqtPe27PnLDro/csPzT+bQ8UXt0qj7nvDnIN4fBbVNXchjcdbC5Wp998lQ6PrHw7TTrLcAWeQJgK1q72pLRUjJaWp1YSI9Vqg9PblRXsx4FXB4fA+WKdN248+Bf3v7GZ++/6VO/23/XUEur4yUgNzwBcBUU2lsH7z04eO/BtZNL1eOT6fHK+pnlrEcBr8ATAFdT58Ge/X9+2+1P33fzP79z8AMHnDcH25mXwNtU/91De/7wpv73DOX6iJ718yvVhyarxyqrU4tZbwFeTgC2tfaBzsEjB5OxkZ1v3pXj61waLRe+dT4tT8w+daqxtpn1GuAiAciHzoM9ydhIMlrqvrkv6y1btzG7VntkKi1XVl6az3oLIAB503P7YDI2UnxguGNPd9Zbtm7xe9V0vDLzxPTmcj3rLRCXAORSoa3Q9469yVhp8IMHWnvy+lGu+sL6zGPT6fjE0o9ns94CEQlAvrXuaBv8vQPF0VL/XUP5/cjN0o9n0/GJmcem6wuOl4DrRwCaRHvSVXxwOBkb6T1czHrLFm0u12eemE7HK4vfq2a9BUIQgGbTdWhnMlZKRktdh3ZmvWWLVl6aT8uV2iNTG7NrWW+BZiYATav3TUkyWio+MNyedGW9ZSsaa5uzT51KyxMXvnW+pZH1GmhGAtDkCm2F/ruGkrGRgXv2t+7I5S2PqycWq+VK9aHJ9fMrWW+BpiIAUbT2tA/eeyAZG+m7c08eXxc36o25r56ulivzz5xt1D0RwFUgAOF07OkuHi0lo6WeNwxmvWUr1s8sp8cr1eOTayeXst4C+SYAcXXf3Perbxd3HuzJesvl22zMP3cuHa/MfeV0Y8PxErAVAhBeoWXnW3YnY6XB+w+2D3RmveaybVRXqw9PpuXKamUh6y2QMwLARYWO1oH37kvGSv3v3dfalb/XxQvfTtPxidknT22uOl4CXhUB4OXa+joG7zuYjJX63rY7dzd81efWa49OpeWJ5Z86bw5egQDwW3Xs25EcLSVjIzte25/1lsu2+MNaOl6Z+fz05tJG1ltgmxIAXtmO1w0kY6XkwVLHvh1Zb7k8m0sbtcemT/39j3ypGP4vAeBVay30vX13MlYavPdgW19H1msuw4sf/trSCzNZr4BtRwC4bK1dbQPv35eMjvTfnY8bKwUALimvR8mToc3V+swTJ2eeONkkN1ZCVALA1m3MraWfmUg/M9EcN1ZCNH4ExNW0PW+s9CMguCRPAFxNSz+aXfrR7Mm/e6EJbqyEpucvJ1dfo96Yf/bs/LNnW/+2beCeA8lYvm+shGYlAFxDm8v1mcdPzDx+4uKNlaOl3juSrEcBFwkA18NGbfX8p39x/tO/aIIbK6FpeAlMNq7njZVeAsMleQIgG4s/qC3+oDb9yefzfmMl5JcAkKVGvTH39Jm5p8/k/cZKyCMBYFvYXNqYf/pM2472zqHu7lvyd/go5JEAkLHWHW0D9+xPRkf679pbaM/ByULQNASAbBTaCn3v3JuM+rIYZMZfPK633sPF4thI8chwx+5r/vkf4P8hAFwnXTfsTI6WktFS1w2+AQDbggBwbXXs7ioeGS6OjfQeLma9BfgNAsA10drTPvjBA8loqe+de32sE7YnAeBqKrS39r97ry92QS4IAFdH75t3JaOl4pHh9mJn1luAV0UAuCLdN/clo6VktNQ53Jv1FuDyCABb0bG3OzlaKo6Wel4/mPUWYIsEgMvQ1tdx8dXunXtaWr3ahXwTAF5ZoaN14L37ktFS//v2tXbl6tXuZmP+2XPrZ5az3gHbkQDw2xVadr5tdzI6UrzvYNtAR9ZrLs/aqaXqQ5PV45Nrp5ay3gLblABwCTte25+MjRQfLHXu35H1lsvT2Nic++qZtDwx/8y5ls1G1nNgWxMA/kfngZ7ig8PJ2MiOW/N3IPPqxEJ6rFJ9eHKjupr1FsgHAaClfaBz8P6DyWhp51t3t+Ttze7man32yVPp+MTCt9Ost0DOCEBcrV1tA+/fl4yO9N89VOjI30H8yy/OpccqtUen6nPrWW+BXBKAeFoLfXfuSUZLg/ceaNuZs1e7LS0t9cWNmcenq+WJxefd8w5XRAAC6XnDYDJaKh4tdezpznrLViz+sJaOV2Yen95c3sh6CzQDAWh+XaXe4tFSMlbqvqkv6y1bsTG3Vnv0RHV8Yvln81lvgaYiAE2rvdhZfGA4GR3p/Z0k6y1b0mi58B/nq+XKzJMnG2ubWa+BJiQAzaZ1R9vAPQeSsVL/XUM5PYh//fxK9eHJarmyOrWY9RZoZgLQJApthb53/fqO9R25/G1t1Bvzz5ytlitzXz3dqPsOF1xzufyXgv+t944kGS0VHxhu35XXO9bXTi5Vj0+mxysO7YHrSQDyquvGX9+xfiivd6w3Njbnvnw6LVfmn3NsA2RAAHKmY0938chwMlrqyfMd6ysTF6rlSvXhqY2aYxsgMwKQD2297QO/Ooj/HTm+Y31zpT77xZPpeGXhO45tgOwJwLZWaG/tf89QMloauGd/a3euDuL/Tcs/mUvLE7VHT9QvOLYBtgsB2KZ6Dhd3/cGh4pHh9sEc37FeX1ifeXw6LVeWXnBsA2w7ArBNDX/i8M637Mp6xdYtfr+Wjk/MfGF6c7me9Rbg0gSAq2ljdq322al0vLLykmMbYLsTAK6GRsuFb55Lj1VmnzzVWHdsA+SDAHBF1s+tVB+arB6rrJ5wbAPkjACwFY16Y/7rZ9Pxifmnzzi2AXJKALg8a9OL6bHJ6vHK+rmVrLcAV0QAeFUa65uzXzpVLVfmv3Guxf/4oSkIAK9g5RcX0nKl9sjkxsxa1luAq0kAuLTN5frME9PVcmXhu9WstwDXhADwcks/nq2WK7XPnagvOLYBmpkAcFH9wnrtsRPV8crSf85mvQW4HgSAloXvVqvlyswXpjdXHNsAgQhAXBu11YvHNvzyQtZbgAwIQDyNlvlvnKuWK7NfcmwDhCYAgayfXa4+NJmWK2snl7LeAmRPAJpfo96Yf/pMOj4x//Wzjm0A/psANLPVqcXq8Ur1+OT6ecc2AC8nAE2osbY5+9Sp9Fjlwjcd2wD8VgLQVFZ+Pp+WK7VHpjbmHNsAvAIBaAabyxszXziZjk8sfr+W9RYgNwQg35ZemEnLlZnHTtQXN7LeAuSMAORSfX699rkT6fjE8otzWW8B8koAcmbhO2k6Xpn94knHNgBXSADyYaO6Wn1kKi1PrE4sZL0FaBICsL1tNuafO5eWK3NfPt3YcGwDcDUJwDa1fnrp9KfOVY9Nrp1ybANwTRRGDt2W9QYAMtCa9QAAsiEAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABNWe9QDI0pt//uGsJ0Q3/cnnz/3rS1mvCMoTAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABCUAAEEJAEBQAgAQlAAABFUYOXRb1hsAyIAnAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIISAICgBAAgKAEACEoAAIL6LwzwToR7ZOmYAAAAAElFTkSuQmCC"

MANIFEST = r"""{
  "name": "XEROX",
  "short_name": "XEROX",
  "description": "My own phone system",
  "start_url": "/",
  "scope": "/",
  "display": "standalone",
  "orientation": "portrait",
  "background_color": "#1e1f29",
  "theme_color": "#1e1f29",
  "icons": [
    {
      "src": "/icon-192.png",
      "sizes": "192x192",
      "type": "image/png",
      "purpose": "any maskable"
    },
    {
      "src": "/icon-512.png",
      "sizes": "512x512",
      "type": "image/png",
      "purpose": "any maskable"
    }
  ]
}"""

SERVICE_WORKER = r"""const V="xerox-v43",SHELL=["/","/manifest.json","/icon-192.png","/icon-512.png"];
self.addEventListener("install",e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(SHELL)));self.skipWaiting()});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==V).map(x=>caches.delete(x)))));self.clients.claim()});
self.addEventListener("fetch",e=>{
  const u=new URL(e.request.url);if(e.request.method!=="GET"||u.origin!==location.origin||u.pathname.startsWith("/api/"))return;
  e.respondWith(caches.match(e.request).then(hit=>{
    const net=fetch(e.request).then(r=>{if(r.ok){const c=r.clone();caches.open(V).then(x=>x.put(e.request,c))}return r}).catch(()=>hit);
    return net.then(r=>r||hit);
  }));
});
"""

PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>XEROX</title>
<script>window.XERR=[];window.BOOT=[];window.xboot=function(n){BOOT.push(n)};
(function(){var n=0,nav='',t0=Date.now();try{n=+(sessionStorage.getItem('xloads')||0)+1;sessionStorage.setItem('xloads',n)}catch(e){}try{nav=performance.getEntriesByType('navigation')[0].type}catch(e){}
setInterval(function(){var e=document.getElementById('bootline');if(e)e.textContent='build __BUILD__ | ok: '+BOOT.join(' ')+' | up '+Math.round((Date.now()-t0)/1000)+'s | load #'+n+' '+nav+(XERR.length?' | ERR '+XERR.length:'')},1000)})();window.onerror=function(m,s,l,c){XERR.push(m+' | line '+l+':'+c);var b=document.getElementById('errbox');if(b){b.style.display='block';b.textContent='XEROX JS error (build __BUILD__):\n'+XERR.join('\n')}};window.addEventListener('unhandledrejection',function(e){window.onerror('promise: '+((e.reason&&e.reason.message)||e.reason),'',0,0)});
function unlock(){var e=document.getElementById('lock');if(e)e.classList.add('up')}</script>
<link rel="manifest" href="/manifest.json">
<meta name="theme-color" content="#1e1f29">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<link rel="icon" href="/icon-192.png">
<link rel="apple-touch-icon" href="/icon-192.png">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;700&display=swap">
<style>
:root{--bg:#1e1f29;--panel:#282a36;--fg:#f8f8f2;--kw:#ff79c6;--str:#50fa7b;--fn:#8be9fd;--cm:#6272a4;--num:#ffb86c;box-sizing:border-box}
*{font-family:'JetBrains Mono',ui-monospace,Menlo,Consolas,monospace;box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{height:100%;margin:0;background:#000;color:var(--fg);overflow:hidden;overscroll-behavior:none}
#os{position:relative;height:100%;overflow:hidden;overflow:clip;background:var(--bg);padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}
.screen{position:absolute;inset:0;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px);display:flex;flex-direction:column;background:var(--bg)}
.kw{color:var(--kw)}.st{color:var(--str)}.fn{color:var(--fn)}.cm{color:var(--cm)}.nu{color:var(--num)}
#bar{display:flex;justify-content:space-between;padding:10px 16px;font-size:12px;border-bottom:1px solid var(--cm)}
#lock{z-index:30;justify-content:center;padding:24px;transition:transform .35s}
#lock.up{transform:translateY(-100%)}
#lt{font-size:64px;font-weight:300;margin:14px 0 6px;color:var(--str)}
.cur{display:inline-block;width:.6em;height:1.1em;background:var(--fg);vertical-align:text-bottom;animation:b 1s steps(1) infinite}
@keyframes b{50%{opacity:0}}
@media(prefers-reduced-motion:reduce){.cur{animation:none}}
.code{padding:16px;font-size:14px;line-height:1.9}
.code .n{display:inline-block;width:2ch;margin-right:1.5ch;text-align:right;color:var(--cm)}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:18px 6px;padding:8px 14px}
.app{background:none;border:0;color:var(--fg);display:flex;flex-direction:column;align-items:center;gap:7px;font-size:11px;cursor:pointer}
.ic{width:60px;height:60px;border-radius:8px;display:grid;place-items:center;font-size:20px;font-weight:700;background:var(--panel);border:1px solid var(--cm)}
#dock{margin:auto 14px 14px;background:var(--panel);border:1px solid var(--cm);border-radius:8px;padding:8px}
#dock .grid{padding:0}
.win{z-index:20;transform:translateY(100%);transition:transform .25s;visibility:hidden}
.win.open{transform:none;visibility:visible}
.top{display:flex;align-items:center;gap:10px;padding:10px 12px;background:var(--panel);border-bottom:1px solid var(--cm)}
.top b{flex:1;font-size:14px;font-weight:400}
.back{background:none;color:var(--kw);border:1px solid var(--kw);border-radius:6px;padding:7px 10px;font-size:13px}
.body{flex:1;overflow:auto;padding:14px}
textarea,input[type=text],input[type=time]{width:100%;background:var(--panel);color:var(--str);border:1px solid var(--cm);border-radius:6px;padding:12px;font-size:15px;line-height:1.6}
#note{flex:1;min-height:0;border:0;border-radius:0;resize:none}
#disp{font-size:34px;text-align:right;padding:16px 4px;min-height:80px;word-break:break-all;color:var(--str)}
.keys{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.keys button{padding:18px 0;font-size:20px;border:1px solid var(--cm);border-radius:6px;background:var(--panel);color:var(--fg)}
.keys .op{color:var(--kw)}
#big{font-size:46px;text-align:center;margin:36px 0 18px;color:var(--num)}
.btn{background:none;color:var(--fn);border:1px solid var(--fn);border-radius:6px;padding:11px 16px;font-size:14px}
label{display:block;margin:16px 0 6px;font-size:13px}
.th{display:flex;flex-wrap:wrap;gap:8px}.th button{background:var(--panel);border:1px solid var(--cm);border-radius:6px;padding:10px 12px;font-size:13px}
 .frame{flex:1;border:0;width:100%;background:#fff}
.ntabs{display:flex;gap:6px;overflow-x:auto;padding:8px 10px;border-bottom:1px solid var(--cm)}
.nt{flex:none;display:flex;align-items:center;gap:8px;padding:8px 10px;border:1px solid var(--cm);border-radius:6px;background:var(--panel);color:var(--fg);font-size:12px}
.nt.on{border-color:var(--fn);color:var(--fn)}.nt .x{color:var(--kw);padding:0 2px}
.bgx{position:absolute!important;left:50%;top:50%;transform:translate(-50%,-50%);margin:0;white-space:pre;font-size:min(4.6vw,3.1vh);line-height:1.2;color:var(--kw);opacity:.25;pointer-events:none;z-index:0!important}
.bgx.h{opacity:.1}.screen>*:not(.bgx){position:relative;z-index:1}
.pl{flex:1;overflow:auto;padding:14px;display:flex;flex-direction:column;gap:14px}.np{word-break:break-all;font-size:14px}
audio,video{width:100%;border-radius:6px;background:#000}video{max-height:42vh}
.ctl{display:flex;gap:8px;flex-wrap:wrap}.ctl label{cursor:pointer}
.pi{display:flex;gap:8px;align-items:center;padding:10px;border:1px solid var(--cm);border-radius:6px;margin-bottom:6px;font-size:13px;word-break:break-all}
.pi.on{border-color:var(--str);color:var(--str)}.pi .x{margin-left:auto;color:var(--kw);padding:0 4px}
.clog{flex:1;overflow:auto;padding:14px;display:flex;flex-direction:column;gap:12px;font-size:14px;line-height:1.5}
.cu,.cb{white-space:pre-wrap;word-break:break-word}
.cform{display:flex;flex-wrap:wrap;gap:8px;padding:10px;border-top:1px solid var(--cm);background:var(--panel)}.cform input{flex:1 1 100%;min-width:0}.cform .btn{flex:1}
.app{touch-action:none;-webkit-user-select:none;user-select:none}.app.dragging{position:relative;z-index:60;opacity:.85}.app.dropt .ic{border-color:var(--fn);border-style:dashed}
input[type=checkbox]{width:auto;margin-right:8px}
:focus-visible{outline:2px solid var(--fn);outline-offset:2px}

/* ---- holo.py (hologram assistant) ---- */
#a-holo .hb{flex:1;min-height:0;display:grid;grid-template-rows:minmax(130px,1fr) auto auto minmax(90px,32%);gap:10px;padding:10px 14px}
.h-stage{position:relative;min-height:0}
#h-orb{position:absolute;left:0;top:0;width:100%;height:100%;display:block}
.h-status{position:absolute;top:0;left:0;right:0;text-align:center;pointer-events:none}
.h-status b{display:block;font-size:20px;letter-spacing:.45em;padding-left:.45em;font-weight:700;color:var(--fg)}
.h-status span{font-size:10px;letter-spacing:.2em;color:var(--cm)}.h-status em{font-style:normal;color:var(--fn)}
#h-wave{position:absolute;bottom:0;left:20%;width:60%;height:22px}
.h-rings{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.h-ring{border:1px solid var(--cm);background:var(--panel);border-radius:6px;padding:6px;display:grid;justify-items:center;position:relative}
.h-ring svg{width:46px;height:46px;transform:rotate(-90deg)}
.h-ring circle{fill:none;stroke-width:4}.h-ring .t{stroke:var(--cm);opacity:.4}
.h-ring .v{stroke:var(--fn);stroke-linecap:round;transition:stroke-dashoffset .6s}
.h-ring .n{position:absolute;left:0;right:0;text-align:center;top:19px;font-size:11px}
.h-ring .l{font-size:9px;letter-spacing:.18em;color:var(--cm)}
.h-log{border:1px solid var(--cm);background:var(--panel);border-radius:6px;min-height:0;display:flex}
.h-log .clog{min-height:0;padding:10px;width:100%;min-width:0;overflow-x:hidden}.h-log,.h-a,.cbk{min-width:0;max-width:100%}
.h-log .clog,.h-log .clog *{font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
.h-log .clog{gap:14px;font-size:15px;line-height:1.65}
.h-u{align-self:flex-end;max-width:86%;background:var(--bg);border:1px solid var(--cm);border-radius:14px 14px 3px 14px;padding:8px 12px;white-space:pre-wrap;word-break:break-word}
.h-a{color:var(--fg);word-break:break-word}.h-a p{margin:0 0 .65em}.h-a p:last-child{margin:0}.h-a b{font-weight:700}
.h-log .h-a code,.h-log .h-a pre{font-family:"JetBrains Mono",ui-monospace,Menlo,Consolas,monospace;font-size:13px;background:var(--bg);border:1px solid var(--cm);border-radius:6px}
.h-a code{padding:1px 5px}.h-a pre{padding:10px;overflow-x:auto;white-space:pre-wrap;margin:.4em 0}
.xi{position:relative;display:inline-block;max-width:100%;margin-top:8px;cursor:zoom-in}
.xi img{display:block;max-width:100%;max-height:200px;width:auto;border-radius:8px}
.xi b,.wrap2 b{position:absolute;left:8px;bottom:8px;font:700 11px/1 'JetBrains Mono',ui-monospace,monospace;letter-spacing:.2em;color:#fff;background:rgba(0,0,0,.55);padding:4px 7px;border-radius:4px;pointer-events:none}
#imgv{position:fixed;inset:0;z-index:70;background:#000;display:none;flex-direction:column;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}
#imgv.open{display:flex}
#imgv .bar2{display:flex;justify-content:space-between;gap:8px;padding:10px 12px}
#imgv .stage2{flex:1;min-height:0;display:grid;place-items:center;padding:8px}
#imgv .wrap2{position:relative;display:inline-block;max-width:100%;max-height:100%}
#imgv .wrap2 img{display:block;max-width:100%;max-height:calc(100vh - 150px);object-fit:contain}
#a-browse .bbar{display:flex;gap:6px;padding:8px 10px;border-bottom:1px solid var(--cm);background:var(--panel)}
#a-browse .bbar input{flex:1;min-width:0;padding:8px 10px;font-size:14px}
#a-browse .bbar button{padding:6px 10px}
.h-a a{color:var(--fn)}
#a-holo .hb>#h-tabs{align-self:start;align-items:center;padding:0 0 2px;border-bottom:0;margin:-4px 0 -4px;min-height:0}#h-tabs .nt{padding:6px 9px;max-width:170px;white-space:nowrap;height:auto}#h-tabs .nt span.tt{overflow:hidden;text-overflow:ellipsis}#h-tabs .pl{color:var(--fn);font-weight:700}
.cbk{margin:.5em 0;border:1px solid var(--cm);border-radius:8px;overflow:hidden;background:var(--bg)}
.cbk .ch{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:5px 8px;background:var(--panel);border-bottom:1px solid var(--cm);font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--cm)}
.cbk .cz{display:flex;gap:6px}.cbk .cz button{padding:3px 9px;font-size:11px;letter-spacing:.05em;border-radius:6px}
.h-log .h-a .cbk pre{margin:0;border:0;border-radius:0;background:var(--bg);padding:10px;overflow-x:auto;white-space:pre;font-size:12.5px;line-height:1.5}
.h-log .h-a .cbk pre.cout{white-space:pre-wrap;border-top:1px dashed var(--cm);color:var(--str)}
#a-tasks .tf{display:flex;flex-direction:column;gap:8px;padding:10px 14px;border-bottom:1px solid var(--cm)}
#a-tasks .tf input{width:100%;box-sizing:border-box;padding:12px;font-size:15px;background:var(--panel);color:var(--fg);border:1px solid var(--cm);border-radius:8px}
#t-list{flex:1;min-height:0;overflow:auto;padding:10px 14px;display:flex;flex-direction:column;gap:10px}
.ti{border:1px solid var(--cm);border-radius:8px;padding:10px;background:var(--panel);min-width:0}
.ti.s-done{border-color:var(--str)}.ti.s-failed{border-color:#ff5555}.ti.s-running{border-color:var(--fn)}
.ti .tt{font-size:15px;word-break:break-word}.tm{font-size:11px;letter-spacing:.08em;color:var(--cm);margin:4px 0}
.ti pre{margin:6px 0 0;padding:8px;background:var(--bg);border:1px solid var(--cm);border-radius:6px;white-space:pre-wrap;word-break:break-word;font-size:12px;max-height:220px;overflow:auto}
.ti pre.cout{color:var(--str)}.ti.s-failed pre.cout{color:#ff8080}
.ti summary{font-size:12px;color:var(--fn);margin-top:6px}
.tb{display:flex;gap:8px;margin-top:8px}.tb button{padding:7px 12px;font-size:12px;border-radius:6px}
#srvbar{position:fixed;left:0;right:0;top:0;z-index:99999;display:none;padding:calc(10px + env(safe-area-inset-top,0px)) 14px 10px;font-size:14px;line-height:1.4;color:#1b1b1b}
#srvbar.show{display:flex;gap:10px;align-items:center}#srvbar.bad{background:#ff5555;animation:sb 1s steps(2) infinite}#srvbar.ok{background:#50fa7b}
#srvbar b{font-size:24px}#srvbar span{flex:1}#srvbar button{padding:6px 10px;border-radius:6px;border:2px solid #1b1b1b;background:#fff;color:#1b1b1b;font-weight:700}
@keyframes sb{50%{background:#ffb86c}}
@media(prefers-reduced-motion:reduce){#srvbar.bad{animation:none}}
#standby{position:fixed;inset:0;z-index:9998;background:#000;display:none;flex-direction:column;align-items:center;justify-content:center;gap:22px;text-align:center;padding:24px}
#standby.show{display:flex}
#sb-c{font:20px ui-monospace,Menlo,monospace;color:#2c3840}
#sb-ti{font:600 20px ui-monospace,Menlo,monospace;letter-spacing:.5em;margin-right:-.5em;color:#7a8a96}
#sb-orb{width:min(80vw,42vh);height:min(80vw,42vh);opacity:.7}
#standby.on #sb-orb{opacity:1}
#sb-st{font:11px ui-monospace,Menlo,monospace;letter-spacing:.3em;color:#3d5560}
#sb-d{font:11px ui-monospace,Menlo,monospace;color:#2c3840;min-height:1.4em;max-width:300px;word-break:break-word}
#sb-t{font:14px/1.5 system-ui,sans-serif;max-width:300px;min-height:4.5em;color:#5b6b77;word-break:break-word}
#sb-h{font:11px system-ui,sans-serif;letter-spacing:.12em;color:#2c3840}
#gt{position:fixed;left:12px;right:12px;bottom:calc(16px + env(safe-area-inset-bottom,0px));z-index:9990;display:none;padding:12px 14px;border:1px solid var(--fn);border-radius:10px;background:var(--panel);color:var(--fg);font-size:14px;line-height:1.5}
#gt.show{display:block}#gt b{color:var(--fn);letter-spacing:.2em;font-size:11px;display:block;margin-bottom:4px}
.ttabs{display:flex;gap:6px;padding:8px 14px 0;border-bottom:1px solid var(--cm)}
.ttabs button{flex:1;padding:9px 4px;font-size:12px;border-radius:8px 8px 0 0;background:var(--panel);color:var(--cm);border:1px solid var(--cm);border-bottom:0;margin-bottom:-1px}
.ttabs button.on{color:var(--fn);border-color:var(--fn);background:var(--bg)}
.ti .tt{cursor:pointer}.ti pre.cout{cursor:pointer}
#a-tasks .tdet{position:absolute;inset:0;z-index:5;display:none;flex-direction:column;background:var(--bg);padding-top:env(safe-area-inset-top,0px)}
#a-tasks .tdet.show{display:flex}
#a-preview.win{z-index:30}
#a-tasks #t-file{z-index:6}
#tf-body{flex:1;min-height:0;overflow:auto;padding:12px 14px calc(14px + env(safe-area-inset-bottom,0px))}
.plan{margin:6px 0}.ps{font-size:13px;line-height:1.7;color:var(--cm)}.ps-done{color:var(--str)}.ps-running{color:var(--fn)}.ps-failed{color:#ff8080}

#td-body{flex:1;min-height:0;overflow:auto;padding:12px 14px calc(14px + env(safe-area-inset-bottom,0px));display:flex;flex-direction:column;gap:8px}
#td-body>*{flex-shrink:0}
#td-body .tt{font-size:17px}
.dp{margin:0;padding:10px;background:var(--panel);border:1px solid var(--cm);border-radius:8px;white-space:pre-wrap;word-break:break-word;font-size:13px;line-height:1.5;max-height:none;overflow:visible}
.dp.cout{color:var(--str)}.dp.err{color:#ff8080}
@media(max-height:640px){.h-rings{display:none}#a-holo .hb{grid-template-rows:minmax(110px,1fr) auto minmax(90px,38%)}}
@media(prefers-reduced-motion:reduce){.h-ring .v{transition:none}}
</style></head>
<body><div id="bootline" style="position:fixed;left:6px;bottom:3px;z-index:2147483647;font:10px monospace;color:#8be9fd;opacity:.8;pointer-events:none">build __BUILD__ | ok:</div><pre id="errbox" onclick="this.style.display='none'" style="display:none;position:fixed;left:0;right:0;top:0;z-index:2147483647;margin:0;padding:8px;background:#7a1020;color:#fff;font:11px monospace;white-space:pre-wrap;max-height:50vh;overflow:auto"></pre>
<div id="os">
 <div id="lock" class="screen" onclick="unlock()" onkeydown="if(event.key==='Enter')unlock()" role="button" tabindex="0" aria-label="Unlock"><pre class="bgx" aria-hidden="true"></pre>
  <div class="cm"># XEROX is locked</div>
  <div id="lt">00:00</div>
  <div id="ld"><span class="kw">date</span> = <span class="st" id="ldv"></span></div>
  <div style="margin-top:56px"><span class="fn">&gt;&gt;&gt;</span> unlock() <span class="cur"></span></div>
  <div class="cm" style="margin-top:10px"># tap anywhere to run</div>
 </div>
 <div id="home" class="screen"><pre class="bgx h" aria-hidden="true"></pre>
  <div id="bar"><span>xerox@phone:~$</span><span id="bt" class="nu">00:00</span></div>
  <div class="code">
   <div><span class="n">1</span><span class="cm"># XEROX home screen</span></div>
   <div><span class="n">2</span><span class="fn">print</span>(<span class="st" id="greet">"Hello"</span>)</div>
   <div><span class="n">3</span><span class="kw">import</span> <span class="fn">apps</span></div>
   <div><span class="n">4</span><span class="cm"># hold an app, then drag it to move it</span></div>
  </div>
  <div class="grid" id="apps"></div>
  <div id="dock"><div class="grid" id="dk"></div></div>
 </div>
 <div id="a-notes" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>notes.py</b></div><div class="ntabs" id="ntabs"></div><textarea id="note" placeholder="# write your notes here..."></textarea></div>
 <div id="a-calc" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>calc.py</b></div><div class="body"><div id="disp">0</div><div class="keys" id="keys"></div></div></div>
 <div id="a-clock" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>timer.py</b></div><div class="body"><div id="big">0:00.0</div><div style="text-align:center"><button class="btn" onclick="sw()" id="swb">start()</button> <button class="btn" onclick="swr()">reset()</button></div></div></div>
 <div id="a-search" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>search.py</b></div><iframe id="sf" class="frame" title="Search"></iframe></div>
 <div id="a-gps" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>gps.py</b></div><iframe id="gf" class="frame" allow="geolocation" title="GPS"></iframe></div>
 <div id="a-music" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>music.py</b></div>
  <div class="pl"><div class="np" id="mnp"></div><audio id="au" controls preload="metadata"></audio>
   <div class="ctl"><button class="btn" onclick="pl.music.step(-1)">prev()</button><button class="btn" onclick="pl.music.step(1)">next()</button><label class="btn">add_files()<input type="file" accept="audio/*" multiple hidden onchange="pl.music.add(this)"></label></div>
   <div id="mlist"></div></div></div>
 <div id="a-video" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>video.py</b></div>
  <div id="vmk" style="padding:10px 14px 0;display:flex;flex-direction:column;gap:8px">
   <div class="cm"># make a video with AI (free, made on your phone)</div>
   <input id="vm-p" placeholder="describe your video..." maxlength="400" autocomplete="off" style="width:100%;padding:10px;border:1px solid var(--cm);border-radius:6px;background:var(--panel);color:var(--fg);font:inherit">
   <div class="ctl"><label class="cm">scenes <select id="vm-n" style="background:var(--panel);color:var(--fg);border:1px solid var(--cm);border-radius:6px;padding:6px"><option>3</option><option selected>4</option><option>5</option><option>6</option></select></label>
    <label class="cm">secs each <select id="vm-s" style="background:var(--panel);color:var(--fg);border:1px solid var(--cm);border-radius:6px;padding:6px"><option>3</option><option selected>4</option><option>5</option><option>6</option></select></label>
    <button class="btn" id="vm-go" type="button">make()</button><button class="btn" id="vm-x" type="button" style="display:none">stop()</button></div>
   <div class="np" id="vm-st"></div>
   <video id="vm-out" controls playsinline style="display:none"></video>
   <div class="ctl"><a class="btn" id="vm-dl" style="display:none">save()</a></div>
  </div>
  <div class="pl"><div class="np" id="vnp"></div><video id="vi" controls playsinline></video>
   <div class="ctl"><button class="btn" onclick="pl.video.step(-1)">prev()</button><button class="btn" onclick="pl.video.step(1)">next()</button><label class="btn">add_files()<input type="file" accept="video/*" multiple hidden onchange="pl.video.add(this)"></label></div>
   <div id="vlist"></div></div></div>
 <div id="a-chat" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>chat.py</b></div>
  <div class="ntabs" id="ctabs"></div>
  <div id="clog" class="clog"></div>
  <form class="cform" onsubmit="csend(event)"><input type="text" id="cin" placeholder="say something... or help" autocomplete="off"><button type="button" class="btn" id="mic" onclick="listen()">listen()</button><button type="button" class="btn" id="vtog" onclick="vtoggle()"></button><label class="btn imgbtn" style="margin:0;cursor:pointer;text-align:center;font-size:14px"><span>image</span><input type="file" accept="image/*" hidden onchange="pickImg(this)"></label><button class="btn">send()</button></form></div>
 <div id="a-alarm" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>alarm.py</b></div>
  <div class="body"><div class="np" id="anext"></div>
   <label for="atime"><span class="kw">time</span> =</label><input type="time" id="atime" value="06:30">
   <label for="alab"><span class="kw">label</span> =</label><input type="text" id="alab" placeholder="wake up">
   <label><input type="checkbox" id="arep">repeat every day</label>
   <div class="ctl" style="margin-top:12px"><button class="btn" onclick="aadd()">add()</button><button class="btn" id="awl" onclick="awake()">keep_awake: off</button></div>
   <div id="alist" style="margin-top:14px"></div>
   <div class="cm" style="margin-top:12px"># alarms only ring while XEROX is open. For a real wake-up alarm, use your phone's Clock app.</div></div></div>
 <div id="ring" class="screen" style="z-index:60;display:none;align-items:center;justify-content:center;text-align:center;padding:24px">
  <div class="cm"># alarm</div><div id="rt" style="font-size:56px;color:var(--num);margin:10px 0">00:00</div><div id="rl" class="st" style="margin-bottom:28px"></div>
  <div class="ctl" style="justify-content:center"><button class="btn" onclick="astop()">stop()</button><button class="btn" onclick="asnooze()">snooze(5)</button></div></div>
 <div id="a-holo" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>holo.py</b></div>
  <div class="hb">
   <div class="h-stage"><canvas id="h-orb"></canvas><div class="h-status"><b>XEROX AI</b><span>CORE STATUS: <em id="h-st">STANDBY</em></span><span id="h-gps" style="display:block;pointer-events:auto;cursor:pointer;margin-top:2px">GPS: OFF</span></div><canvas id="h-wave"></canvas></div>
   <div class="h-rings">
    <div class="h-ring"><svg viewBox="0 0 50 50"><circle class="t" cx="25" cy="25" r="20"/><circle class="v" id="h-r1" cx="25" cy="25" r="20"/></svg><span class="n" id="h-n1">--</span><span class="l">BATTERY</span></div>
    <div class="h-ring"><svg viewBox="0 0 50 50"><circle class="t" cx="25" cy="25" r="20"/><circle class="v" id="h-r2" cx="25" cy="25" r="20"/></svg><span class="n" id="h-n2">--</span><span class="l">FPS</span></div>
    <div class="h-ring"><svg viewBox="0 0 50 50"><circle class="t" cx="25" cy="25" r="20"/><circle class="v" id="h-r3" cx="25" cy="25" r="20"/></svg><span class="n" id="h-n3">--</span><span class="l">UPTIME</span></div>
   </div>
   <div class="ntabs" id="h-tabs" aria-label="chats"></div>
   <div class="h-log"><div class="clog" id="h-log" aria-live="polite"></div></div>
  </div>
  <div class="ntabs" id="h-chips"><button class="nt" data-q="time">time</button><button class="nt" data-q="help">help</button><button class="nt" data-q="who made you">who made you</button><button class="nt" data-q="tell me a joke">tell me a joke</button><button class="nt" id="h-wake" type="button">wake: off</button><button class="nt" id="h-sb" type="button">standby</button></div>
  <form class="cform" id="h-form"><input type="text" id="h-in" placeholder="ask XEROX AI..." autocomplete="off"><button type="button" class="btn" id="h-mic">listen()</button><button type="button" class="btn" id="h-vox"></button><button type="button" class="btn" id="h-voice">voice</button><label class="btn imgbtn" style="margin:0;cursor:pointer;text-align:center;font-size:14px"><span>image</span><input type="file" accept="image/*" hidden onchange="pickImg(this)"></label><button class="btn">send()</button></form></div>
 <div id="a-browse" class="screen win"><div class="top"><button class="back" onclick="closeBrowse()">exit()</button><b><span class="cm"># </span>browser.py</b></div>
  <div class="bbar"><button class="btn" id="bb" aria-label="Back">&lt;</button><button class="btn" id="br" aria-label="Reload">&#8635;</button><input type="text" id="burl" placeholder="type a website or search..." autocomplete="off" autocapitalize="off"><button class="btn" id="bgo">go()</button><button class="btn" id="bx">chrome</button></div>
  <iframe id="bframe" class="frame" sandbox="allow-same-origin" title="Web page"></iframe></div>
 <div id="a-preview" class="screen win"><div class="top"><button class="back" onclick="closePreview()">exit()</button><b><span class="cm"># </span>preview.html</b></div><iframe id="pframe" class="frame" sandbox="allow-scripts allow-forms allow-modals" title="Preview"></iframe></div>
 <div id="gt" role="status"></div>
 <div id="standby" role="dialog" aria-label="Standby"><div id="sb-ti">XEROX AI</div><canvas id="sb-orb" aria-hidden="true"></canvas><div id="sb-st">STANDBY</div><div id="sb-c"></div><div id="sb-t"></div><div id="sb-d"></div><div id="sb-h">TAP ANYWHERE TO LEAVE STANDBY</div></div>
 <div id="srvbar" role="alert"><b>&#9888;</b><span id="srvtxt"></span><button id="srvmute" type="button">mute</button></div>
 <div id="a-tasks" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>tasks.py</b><button type="button" id="t-full" class="back" style="margin-left:auto">full</button></div>
  <div class="tf"><input id="t-in" placeholder="to-do, coding job or big project..." autocomplete="off" maxlength="600"><div class="tb"><button type="button" onclick="tkAdd('todo')">add to-do</button><button type="button" onclick="tkAdd('job')">give job</button><button type="button" onclick="tkAdd('project')">build project</button></div></div>
  <div class="ttabs" id="t-tabs"></div>
  <div id="t-list"></div>
  <div id="t-detail" class="tdet"><div class="top"><button class="back" onclick="tkClose()">back()</button><b id="td-ti"></b></div><div id="td-body"></div></div>
  <div id="t-file" class="tdet"><div class="top"><button class="back" onclick="tkFileClose()">back()</button><b id="tf-ti"></b><button type="button" id="tf-copy" class="back" style="margin-left:auto">copy</button></div><div id="tf-body"><pre id="tf-pre" class="dp"></pre></div></div></div>
 <div id="imgv" role="dialog" aria-label="Image viewer"><div class="bar2"><button class="back" onclick="imgClose()">close()</button><button class="btn" onclick="imgSave()">save()</button></div><div class="stage2" onclick="if(event.target===this)imgClose()"><div class="wrap2"><img id="imgv-img" alt="Generated image"><b>XEROX</b></div></div></div>
 <div id="a-set" class="screen win"><div class="top"><button class="back" onclick="closeApp()">exit()</button><b><span class="cm"># </span>config.py</b></div><div class="body">
  <label for="nm"><span class="kw">name</span> =</label><input type="text" id="nm" oninput="saveName()" placeholder="your name">
  <label><span class="kw">theme</span> =</label><div class="th" id="themes"></div>
 </div></div>
</div>
<script>
const $=id=>document.getElementById(id);
const esc=s=>s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
(function(){const n=17;let x='';for(let r=0;r<n;r++){for(let c=0;c<n;c++)x+=(Math.abs(c-r)<=1||Math.abs(c-(n-1-r))<=1)?'o ':'  ';x+='\n'}document.querySelectorAll('.bgx').forEach(e=>e.textContent=x)})();
const store={get(k,d){try{const v=localStorage.getItem(k);return v===null?d:v}catch(e){return d}},set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};
const APPS=[["notes","{ }","notes.py"],["calc","+=","calc.py"],["search","q=","search.py"],["chat","AI","chat.py"],["holo","(o)","holo.py"],["tasks","[x]","tasks.py"],["gps","(+)","gps.py"],["browse","www","browser.py"],["music","|>","music.py"],["video","[>]","video.py"],["alarm","zZ","alarm.py"],["clock","0:0","timer.py"],["set","::","config.py"]];
const THEMES={
 dracula:{bg:"#1e1f29",panel:"#282a36",fg:"#f8f8f2",kw:"#ff79c6",str:"#50fa7b",fn:"#8be9fd",cm:"#6272a4",num:"#ffb86c"},
 python:{bg:"#0f1a2b",panel:"#16253b",fg:"#e8eefc",kw:"#ffd43b",str:"#7fd1ae",fn:"#6aa6e6",cm:"#5b7391",num:"#ffd43b"},
 matrix:{bg:"#030803",panel:"#081408",fg:"#b9ffb9",kw:"#00ff66",str:"#7dff7d",fn:"#00cc55",cm:"#2d6a2d",num:"#a6ff00"},
 mono:{bg:"#1a1a1a",panel:"#242424",fg:"#e6e6e6",kw:"#e6e6e6",str:"#bdbdbd",fn:"#ffffff",cm:"#777777",num:"#d0d0d0"}};
function theme(n){const t=THEMES[n]||THEMES.dracula;for(const k in t)document.documentElement.style.setProperty('--'+k,t[k]);store.set('theme',n)}
$('themes').innerHTML=Object.keys(THEMES).map(n=>`<button onclick="theme('${n}')" style="color:${THEMES[n].str}">${n}</button>`).join('');
theme(store.get('theme','dracula'));
function tick(){const d=new Date(),t=d.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});$('lt').textContent=t;$('bt').textContent=t;
 $('ldv').textContent='"'+d.toLocaleDateString([],{weekday:'long',day:'numeric',month:'long'})+'"';
 const h=d.getHours(),n=store.get('name','');$('greet').textContent='"'+(h<12?'Good morning':h<18?'Good afternoon':'Good evening')+(n?', '+n:'')+'"'}
setInterval(tick,1000);tick();
function unlock(){$('lock').classList.add('up')}
{const o=$('os'),fix=()=>{if(o.scrollTop||o.scrollLeft){o.scrollTop=0;o.scrollLeft=0}};o.addEventListener('scroll',fix);window.addEventListener('scroll',()=>scrollTo(0,0));fix()}
const mk=a=>`<button class="app" data-id="${a[0]}" onclick="openApp('${a[0]}')"><span class="ic fn">${a[1]}</span>${a[2]}</button>`;
let order=[];try{order=JSON.parse(store.get('order_v1','[]'))}catch(e){}
function drawApps(){const m={};APPS.forEach(a=>m[a[0]]=a);const o=order.filter(k=>m[k]);APPS.forEach(a=>{if(!o.includes(a[0]))o.push(a[0])});order=o;$('apps').innerHTML=o.map(k=>mk(m[k])).join('')}
drawApps();
(function(){let el=null,timer=null,sx=0,sy=0,drag=false;const g=$('apps');
 g.addEventListener('contextmenu',e=>e.preventDefault());
 g.addEventListener('pointerdown',e=>{const b=e.target.closest('.app');if(!b)return;el=b;sx=e.clientX;sy=e.clientY;drag=false;clearTimeout(timer);timer=setTimeout(()=>{drag=true;b.classList.add('dragging');if(navigator.vibrate)navigator.vibrate(30)},350)});
 document.addEventListener('pointermove',e=>{if(!el)return;const dx=e.clientX-sx,dy=e.clientY-sy;
  if(!drag){if(Math.abs(dx)+Math.abs(dy)>10){clearTimeout(timer);el=null}return}
  e.preventDefault();el.style.transform='translate('+dx+'px,'+dy+'px) scale(1.15)';el.style.pointerEvents='none';
  const t=document.elementFromPoint(e.clientX,e.clientY),tb=t&&t.closest?t.closest('#apps .app'):null;
  g.querySelectorAll('.dropt').forEach(x=>x.classList.remove('dropt'));if(tb&&tb!==el)tb.classList.add('dropt')},{passive:false});
 const end=e=>{clearTimeout(timer);if(!el)return;
  if(drag){window._dz=true;setTimeout(()=>{window._dz=false},400);
   const t=document.elementFromPoint(e.clientX,e.clientY),tb=t&&t.closest?t.closest('#apps .app'):null;
   if(tb&&tb!==el){const a=order.indexOf(el.dataset.id),b=order.indexOf(tb.dataset.id);order.splice(b,0,order.splice(a,1)[0]);store.set('order_v1',JSON.stringify(order))}
   drawApps()}
  el=null;drag=false};
 document.addEventListener('pointerup',end);document.addEventListener('pointercancel',end)})();$('dk').innerHTML=APPS.filter(a=>'notes calc search set'.includes(a[0])).map(mk).join('');
let cur=null;
function openApp(n){if(window._dz)return;if(n==='tasks'&&window.tkLoad)window.tkLoad();cur=$('a-'+n);cur.classList.add('open');if(n==='search'&&!$('sf').getAttribute('src'))$('sf').src='/search';if(n==='gps'&&!$('gf').getAttribute('src'))$('gf').src='/gps'}
function closeApp(){$('vi').pause();if(window.speechSynthesis)speechSynthesis.cancel();if(cur){cur.classList.remove('open');cur=null}}
let notes;try{notes=JSON.parse(store.get('notes_v1','null'))}catch(e){notes=null}
if(!notes||!notes.list||!notes.list.length){notes={list:[{id:1,t:store.get('note','')}],on:1,next:2}}
const nsave=()=>store.set('notes_v1',JSON.stringify(notes));
const ncur=()=>notes.list.find(n=>n.id===notes.on);
const ntitle=(n,i)=>((n.t||'').trim().split('\n')[0].slice(0,12))||('note_'+(i+1));
function ntabs(){$('ntabs').innerHTML=notes.list.map((n,i)=>`<button class="nt${n.id===notes.on?' on':''}" onclick="nsel(${n.id})">${esc(ntitle(n,i))}${n.id===notes.on&&notes.list.length>1?`<span class="x" onclick="event.stopPropagation();ndel(${n.id})">\u2715</span>`:''}</button>`).join('')+'<button class="nt" onclick="nadd()" aria-label="New note">+</button>'}
function nrender(){ntabs();$('note').value=ncur().t}
function nsel(id){notes.on=id;nsave();nrender()}
function nadd(){const id=notes.next++;notes.list.push({id:id,t:''});notes.on=id;nsave();nrender();$('note').focus()}
function ndel(id){const n=notes.list.find(x=>x.id===id);if(n.t.trim()&&!confirm('Delete this note?'))return;const i=notes.list.indexOf(n);notes.list.splice(i,1);notes.on=notes.list[Math.max(0,i-1)].id;nsave();nrender()}
$('note').oninput=e=>{ncur().t=e.target.value;nsave();ntabs()};
nrender();
let ex='';
'C ( ) ÷ 7 8 9 × 4 5 6 − 1 2 3 + 0 . ⌫ ='.split(' ').forEach(k=>{const b=document.createElement('button');b.textContent=k;if('÷×−+=C⌫'.includes(k))b.className='op';b.onclick=()=>press(k);$('keys').appendChild(b)});
function press(k){if(k==='C')ex='';else if(k==='⌫')ex=ex.slice(0,-1);else if(k==='='){try{const r=Function('"use strict";return ('+ex.replace(/÷/g,'/').replace(/×/g,'*').replace(/−/g,'-')+')')();ex=String(Math.round(r*1e9)/1e9)}catch(e){ex='';$('disp').textContent='SyntaxError';return}}else ex+=k;$('disp').textContent=ex||'0'}
const idb=new Promise(res=>{try{const q=indexedDB.open('xerox_media',1);q.onupgradeneeded=()=>q.result.createObjectStore('m',{keyPath:'id',autoIncrement:true});q.onsuccess=()=>res(q.result);q.onerror=()=>res(null)}catch(e){res(null)}});
function dbDo(mode,fn){return idb.then(db=>db?new Promise(res=>{try{const t=db.transaction('m',mode),r=fn(t.objectStore('m'));t.oncomplete=()=>res(r&&r.result);t.onerror=()=>res(null);t.onabort=()=>res(null)}catch(e){res(null)}}):null)}
try{navigator.storage&&navigator.storage.persist&&navigator.storage.persist()}catch(e){}
const pl={};
function mkPlayer(key,k,id){const el=$(id),o={list:[],i:-1};
 o.draw=()=>{const c=o.list[o.i];
  $(k+'np').innerHTML='<span class="kw">now_playing</span> = '+(c?'<span class="st">"'+esc(c.n)+'"</span>':'<span class="nu">None</span>');
  $(k+'list').innerHTML=o.list.map((x,i)=>`<div class="pi${i===o.i?' on':''}" onclick="pl.${key}.play(${i})"><span class="cm">[${i}]</span> ${esc(x.n)}${x.us?' <span class="nu">(not saved)</span>':''}<span class="x" onclick="event.stopPropagation();pl.${key}.rm(${i})">\u2715</span></div>`).join('')||'<div class="cm"># tap add_files(): files you add are saved on this phone</div>'};
 o.play=i=>{if(i<0||i>=o.list.length)return;o.i=i;el.src=o.list[i].u;el.play().catch(()=>{});o.draw();
  if(key==='music'&&'mediaSession' in navigator){try{navigator.mediaSession.metadata=new MediaMetadata({title:o.list[i].n,artist:'XEROX'});navigator.mediaSession.setActionHandler('previoustrack',()=>o.step(-1));navigator.mediaSession.setActionHandler('nexttrack',()=>o.step(1))}catch(e){}}};
 o.step=d=>{if(o.list.length)o.play((o.i+d+o.list.length)%o.list.length)};
 o.add=inp=>{[...inp.files].forEach(f=>{const x={n:f.name,u:URL.createObjectURL(f)};o.list.push(x);dbDo('readwrite',st=>st.add({kind:key,n:f.name,b:f})).then(id=>{if(id==null)x.us=true;else x.id=id;o.draw()})});inp.value='';if(o.i<0&&o.list.length)o.play(0);else o.draw()};
 o.rm=i=>{const x=o.list[i];if(x.id!=null)dbDo('readwrite',st=>st.delete(x.id));URL.revokeObjectURL(x.u);o.list.splice(i,1);if(i===o.i){el.pause();el.removeAttribute('src');el.load();o.i=-1;if(o.list.length)o.play(Math.min(i,o.list.length-1))}else if(i<o.i)o.i--;o.draw()};
 el.onended=()=>{if(o.i<o.list.length-1)o.step(1)};
 o.draw();dbDo('readonly',st=>st.getAll()).then(all=>{(all||[]).filter(r=>r.kind===key).forEach(r=>o.list.push({id:r.id,n:r.n,u:URL.createObjectURL(r.b)}));o.draw()});return o}
pl.music=mkPlayer('music','m','au');pl.video=mkPlayer('video','v','vi');
const WELCOME='hi! I am XEROX AI.\ntry: time, 12*(3+4), or help';
let cs;try{cs=JSON.parse(store.get('chats_v1','null'))}catch(e){cs=null}
if(!cs||!cs.list||!cs.list.length){let old=[];try{old=JSON.parse(store.get('chat_v1','[]'))}catch(e){}cs={list:[{id:1,log:old.length?old:[{r:'b',t:WELCOME}]}],on:1,next:2}}
const csave=()=>store.set('chats_v1',JSON.stringify(cs));
const ccur=()=>cs.list.find(c=>c.id===cs.on);
const ctitle=(c,i)=>{const u=c.log.find(m=>m.r==='u');return u?u.t.slice(0,12):'chat_'+(i+1)};
function ctabs(){$('ctabs').innerHTML=cs.list.map((c,i)=>`<button class="nt${c.id===cs.on?' on':''}" onclick="csel(${c.id})">${esc(ctitle(c,i))}${c.id===cs.on&&cs.list.length>1?`<span class="x" onclick="event.stopPropagation();cdel(${c.id})">\u2715</span>`:''}</button>`).join('')+'<button class="nt" onclick="cadd()" aria-label="New chat">+</button>'}
function cdraw(){ctabs();$('clog').innerHTML=ccur().log.map(m=>m.r==='u'?`<div class="cu"><span class="fn">&gt;&gt;&gt;</span> ${esc(m.t)}</div>`:`<div class="cb"><span class="kw">ai</span>.say(<span class="st">"${esc(m.t)}"</span>)${m.k?'<br><a class="btn" style="display:inline-block;margin-top:8px;text-decoration:none" href="'+esc(m.k)+'"'+(/^https?:/.test(m.k)?' onclick="openBrowse(this.href);return false"':'')+'>open()</a>':''}${m.img?'<span class="xi" role="button" tabindex="0" data-src="'+esc(m.img)+'" onclick="imgOpen(this.dataset.src)"><img src="'+esc(m.img)+'" alt="creating image..." onload="document.getElementById(\'clog\').scrollTop=1e9" onerror="this.alt=\'The image service did not respond. Try again in a minute.\'"><b>XEROX</b></span>':''}</div>`).join('');$('clog').scrollTop=1e9}
function csel(id){cs.on=id;csave();cdraw()}
function cadd(){const id=cs.next++;cs.list.push({id:id,log:[{r:'b',t:WELCOME}]});cs.on=id;csave();cdraw();$('cin').focus()}
function cdel(id){const c=cs.list.find(x=>x.id===id);if(c.log.some(m=>m.r==='u')&&!confirm('Delete this chat?'))return;const i=cs.list.indexOf(c);cs.list.splice(i,1);cs.on=cs.list[Math.max(0,i-1)].id;csave();cdraw()}
async function csend(e){e.preventDefault();const img=window.takeImg?window.takeImg():null,i=$('cin'),t=i.value.trim()||(img?'Read this image':'');if(!t)return;i.value='';const c=ccur();c.log.push({r:'u',t:(img?'[image] ':'')+t});cdraw();let a,im='';const ac=img?null:appCmd(t),al=(ac||img)?null:alarmCmd(t);
 if(ac){a=ac.m}
 else if(al){a=al.m}
 else try{const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({msg:t,image:img,geo:window.GEO||null,history:c.log.slice(0,-1).filter(m=>m.t!==WELCOME).slice(-10)})});const d=await r.json();a=d.reply;im=d.image||''}catch(x){a='Server is not running. Run xerox.py in Pydroid 3.'}
 c.log.push({r:'b',t:a,k:(ac&&ac.l)||'',img:im});if(c.log.length>60)c.log.splice(0,c.log.length-60);csave();cdraw();say(a);if(ac&&ac.l)go(ac.l)}
cdraw();
const VOICE_LANG='en-US';
let vout=store.get('voice_out','0')==='1';
function vlabel(){$('vtog').textContent='speak: '+(vout?'on':'off')}
function vtoggle(){vout=!vout;store.set('voice_out',vout?'1':'0');vlabel();if(!vout&&window.speechSynthesis)speechSynthesis.cancel()}
function say(t){if(!vout||!window.speechSynthesis)return;speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(t);u.lang=VOICE_LANG;u.rate=0.8;speechSynthesis.speak(u)}
function listen(){const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(!SR){alert('Voice input is not supported in this browser.');return}
 const r=new SR(),b=$('mic');r.lang=VOICE_LANG;r.interimResults=false;r.maxAlternatives=1;b.textContent='listening...';
 r.onresult=e=>{$('cin').value=e.results[0][0].transcript;csend(new Event('submit'))};
 r.onerror=e=>{b.textContent='listen()';if(e.error==='not-allowed')alert('Allow the microphone for Chrome, then try again.')};
 r.onend=()=>{b.textContent='listen()'};
 try{r.start()}catch(x){b.textContent='listen()'}}
vlabel();
/*ALARM*/
let alarms;try{alarms=JSON.parse(store.get('alarms_v1','[]'))}catch(e){alarms=[]}
const asave=()=>store.set('alarms_v1',JSON.stringify(alarms));
const p2=n=>String(n).padStart(2,'0');
function adraw(){
 $('anext').innerHTML='<span class="kw">alarms_on</span> = <span class="nu">'+alarms.filter(a=>a.on).length+'</span>';
 $('alist').innerHTML=alarms.map((a,i)=>`<div class="pi${a.on?' on':''}" onclick="atog(${a.id})"><span class="cm">[${i}]</span> ${p2(a.h)}:${p2(a.m)} ${esc(a.label||'')}${a.rep?' <span class="nu">daily</span>':''} <span class="cm">${a.on?'on':'off'}</span><span class="x" onclick="event.stopPropagation();adel(${a.id})">\u2715</span></div>`).join('')||'<div class="cm"># no alarms yet</div>'}
function addAlarm(h,m,label,rep){alarms.push({id:Date.now()+Math.floor(Math.random()*1000),h:h,m:m,label:label,rep:rep,on:true,last:''});asave();adraw()}
function aadd(){const v=$('atime').value;if(!v)return;const p=v.split(':').map(Number);addAlarm(p[0],p[1],$('alab').value.trim(),$('arep').checked);$('alab').value='';
 try{if(window.Notification&&Notification.permission==='default')Notification.requestPermission()}catch(e){}}
function atog(id){const a=alarms.find(x=>x.id===id);if(a){a.on=!a.on;a.last='';asave();adraw()}}
function adel(id){alarms=alarms.filter(x=>x.id!==id);asave();adraw()}
let ringing=null,bt=null,actx=null;
function aud(){try{if(!actx)actx=new (window.AudioContext||window.webkitAudioContext)();if(actx.state==='suspended')actx.resume()}catch(e){}}
document.addEventListener('pointerdown',aud);
function beep(){if(!actx)return;const o=actx.createOscillator(),g=actx.createGain();o.type='square';o.frequency.value=880;g.gain.value=.15;o.connect(g);g.connect(actx.destination);o.start();o.stop(actx.currentTime+.25)}
function ring(a){ringing=a;$('rt').textContent=p2(a.h)+':'+p2(a.m);$('rl').textContent=a.label||'wake up!';$('ring').style.display='flex';aud();clearInterval(bt);
 bt=setInterval(()=>{beep();if(navigator.vibrate)navigator.vibrate([300,150,300])},900);
 try{if(window.Notification&&Notification.permission==='granted')new Notification('XEROX alarm',{body:a.label||p2(a.h)+':'+p2(a.m)})}catch(e){}}
function astop(){clearInterval(bt);bt=null;$('ring').style.display='none';ringing=null}
function asnooze(){const a=ringing;astop();if(!a)return;const d=new Date(Date.now()+5*60000);addAlarm(d.getHours(),d.getMinutes(),'snooze',false)}
function acheck(){if(ringing)return;const d=new Date(),day=d.toDateString(),nm=d.getHours()*60+d.getMinutes();
 for(const a of alarms){if(!a.on||a.last===day)continue;const t=a.h*60+a.m;if(nm>=t&&nm-t<=2){a.last=day;if(!a.rep)a.on=false;asave();adraw();ring(a);break}}}
setInterval(acheck,1000);
let wl=null,wantWake=false;
async function awake(){wantWake=!wantWake;try{if(wantWake){wl=await navigator.wakeLock.request('screen')}else if(wl){await wl.release();wl=null}}catch(e){wantWake=false;wl=null}$('awl').textContent='keep_awake: '+(wantWake?'on':'off')}
document.addEventListener('visibilitychange',async()=>{if(wantWake&&document.visibilityState==='visible'){try{wl=await navigator.wakeLock.request('screen')}catch(e){}}});
function alarmCmd(t){const l=t.toLowerCase();if(!/\balarm\b|wake me/.test(l)||!/\b(set|add|make|create|wake|at)\b/.test(l))return null;
 const m=l.match(/(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?/);if(!m)return null;
 let h=+m[1],mi=+(m[2]||0);const ap=m[3]?m[3][0]:'';if(ap==='p'&&h<12)h+=12;if(ap==='a'&&h===12)h=0;
 if(h>23||mi>59)return{m:'That time does not look right.'};
 addAlarm(h,mi,'',/every day|daily/.test(l));return{m:'Alarm set for '+p2(h)+':'+p2(mi)+'. It rings only while XEROX is open.'}}
adraw();
/*ENDALARM*/
/*APPCMD*/
const OPENERS=[
 [/youtube/,'YouTube','intent://www.youtube.com/#Intent;scheme=https;package=com.google.android.youtube;S.browser_fallback_url=https%3A%2F%2Fwww.youtube.com;end'],
 [/whats\s?app/,'WhatsApp','intent://send/#Intent;scheme=whatsapp;package=com.whatsapp;S.browser_fallback_url=https%3A%2F%2Fwa.me;end'],
 [/facebook/,'Facebook','intent://www.facebook.com/#Intent;scheme=https;package=com.facebook.katana;S.browser_fallback_url=https%3A%2F%2Fwww.facebook.com;end'],
 [/spotify/,'Spotify','spotify:'],
 [/\b(phone|dialer|dial)\b/,'Phone','tel:'],
 [/\b(messages|sms)\b/,'Messages','sms:'],
 [/\bmaps?\b/,'Maps','geo:0,0?q='],
 [/\b(email|gmail|mail)\b/,'Email','mailto:'],
 [/\b(chrome|google|browser)\b/,'Google in a new Chrome tab','https://www.google.com']];
function appCmd(t){const l=t.toLowerCase();
 if(!/\b(open|launch|start)\b/.test(l))return null;
 if(/\bsettings?\b/.test(l))return null;
 const um=t.match(/\b(?:open|go to|visit|launch|start)\s+((?:https?:\/\/|www\.)\S+|[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|io|co|mw|edu|gov|info|app|dev|me|tv|ai)(?:\/\S*)?)/i);
 if(um){let u=um[1].replace(/[.,!?]+$/,'');if(!/^https?:/i.test(u))u='https://'+u;return{m:'Opening '+u.replace(/^https?:\/\//,'')+'... if nothing happens, tap open() below.',l:u}}
 for(const o of OPENERS)if(o[0].test(l))return{m:'Opening '+o[1]+'... if nothing happens, tap open() below.',l:o[2]};
 return null}
function go(u){if(/^https?:/.test(u)){if(window.openBrowse)openBrowse(u);else window.open(u,'_blank')}else location.href=u}
/*END*/
let t0=0,run=false,acc=0,iv;
function sw(){if(!run){run=true;t0=Date.now();iv=setInterval(draw,100);$('swb').textContent='stop()'}else{run=false;acc+=Date.now()-t0;clearInterval(iv);$('swb').textContent='start()'}}
function swr(){run=false;acc=0;clearInterval(iv);$('swb').textContent='start()';draw()}
function draw(){const s=(acc+(run?Date.now()-t0:0))/1000;$('big').textContent=Math.floor(s/60)+':'+(s%60).toFixed(1).padStart(4,'0')}
$('nm').value=store.get('name','');function saveName(){store.set('name',$('nm').value.trim());tick()}
if("serviceWorker" in navigator){window.addEventListener("load",()=>navigator.serviceWorker.register("/sw.js").catch(()=>{}))}
try{xboot('1')}catch(e){}
</script>
<script>
/* holo.py: hologram front end for the XEROX AI backend (/api/chat). Uses chat.py helpers: appCmd, alarmCmd, go, store, esc. */
(function(){
 const H=id=>document.getElementById(id),win=H('a-holo');
 const LABEL={idle:'STANDBY',listening:'LISTENING',thinking:'THINKING',speaking:'SPEAKING'};
 let state='idle',amp=.2,frames=0,lastF=performance.now(),fps=0,battery=null,rec=null,spT=null;
 const t0=Date.now();let vox=store.get('hud_vox','1')==='1';
 const GREET=()=>({r:'b',t:'hello'+(store.get('name','')?', '+store.get('name',''):'')+'. I am XEROX AI. Type below, tap a shortcut, or tap listen() and talk.'});
 let log=[GREET()],cid='',chats=[];const LOGS={},LOGMAX=300;
 function setState(s){state=s;H('h-st').textContent=LABEL[s];H('h-mic').textContent=s==='listening'?'listening...':'listen()'}
 function vlab(){H('h-vox').textContent='speak: '+(vox?'on':'off')}vlab();
 const CODES=[],OUT={},EXT={python:'py',py:'py',html:'html',javascript:'js',js:'js',css:'css',json:'json',bash:'sh',sh:'sh',markdown:'md',md:'md'};
 function hsh(s){let h=0;for(let i=0;i<s.length;i++)h=(h*31+s.charCodeAt(i))|0;return h}
 function blk(i){const o=CODES[i],can=/^(python|py|html)$/.test(o.l),out=OUT[hsh(o.c)];
  return '<div class="cbk"><div class="ch"><span>'+esc(o.l)+'</span><span class="cz"><button type="button" onclick="codeAct('+i+',\'copy\')">copy</button><button type="button" onclick="codeAct('+i+',\'save\')">save</button>'+(can?'<button type="button" onclick="codeAct('+i+',\'run\')">run</button>':'')+'</span></div><pre>'+esc(o.c)+'</pre>'+(out?'<pre class="cout">'+esc(out)+'</pre>':'')+'</div>'}
 function md(s){const code=[];s=s.replace(/```([\w+-]*)[ \t]*\n([\s\S]*?)```/g,(m,l,c)=>{CODES.push({l:(l||'text').toLowerCase(),c:c.replace(/\n$/,'')});code.push(CODES.length-1);return '\u0000'+(code.length-1)+'\u0000'});s=esc(s);
  s=s.replace(/\[([^\]\n]+)\]\((https?:\/\/[^)\s]+)\)/g,'<a href="$2" onclick="openBrowse(this.href);return false">$1</a>').replace(/(^|[\s(])(https?:\/\/[^\s<]*[^\s<.,;:!?)])/g,'$1<a href="$2" onclick="openBrowse(this.href);return false">$2</a>').replace(/`([^`\n]+)`/g,'<code>$1</code>').replace(/\*\*([^*\n]+)\*\*/g,'<b>$1</b>').replace(/(^|[\s(])\*([^*\n]+)\*(?=[\s).,!?:;]|$)/g,'$1<i>$2</i>')
   .replace(/^#{1,4}\s+(.+)$/gm,'<b>$1</b>').replace(/^\s*[-*]\s+/gm,'• ').replace(/\n{2,}/g,'</p><p>').replace(/\n/g,'<br>');
  return '<p>'+s.replace(/\u0000(\d+)\u0000/g,(m,i)=>blk(code[+i]))+'</p>'}
 function redraw(){CODES.length=0;H('h-log').innerHTML=log.map(m=>m.r==='u'?`<div class="h-u">${esc(m.t)}</div>`:`<div class="h-a">${md(m.s!==undefined?m.s:m.t)}${m.k?'<a class="btn" style="display:inline-block;margin-top:8px;text-decoration:none" href="'+esc(m.k)+'"'+(/^https?:/.test(m.k)?' onclick="openBrowse(this.href);return false"':'')+'>open()</a>':''}${m.img?'<span class="xi" role="button" tabindex="0" data-src="'+esc(m.img)+'" onclick="imgOpen(this.dataset.src)"><img src="'+esc(m.img)+'" alt="creating image..." onload="document.getElementById(\'h-log\').scrollTop=1e9" onerror="this.alt=\'The image service did not respond. Try again in a minute.\'"><b>XEROX</b></span>':''}</div>`).join('');H('h-log').scrollTop=1e9}
 function note(i,msg){OUT[hsh(CODES[i].c)]=msg;redraw()}
 const hdr=()=>({'Content-Type':'application/json','X-Xerox-Token':window.XT});
 window.codeAct=async function(i,a){const o=CODES[i];if(!o)return;
  if(a==='copy'){try{await navigator.clipboard.writeText(o.c);note(i,'Copied.')}catch(e){const t=document.createElement('textarea');t.value=o.c;document.body.appendChild(t);t.select();let ok=false;try{ok=document.execCommand('copy')}catch(x){}t.remove();note(i,ok?'Copied.':'Could not copy. Press and hold the code to select it.')}return}
  if(a==='save'){const nm=prompt('Save as (file name):','script_'+Date.now().toString(36)+'.'+(EXT[o.l]||'txt'));if(!nm)return;
   try{const r=await fetch('/api/code/save',{method:'POST',headers:hdr(),body:JSON.stringify({name:nm,code:o.c})}),d=await r.json();note(i,d.ok?'Saved as '+d.name+' in the xerox_projects folder next to xerox.py.':(d.error||'Could not save.'))}catch(e){note(i,'Server is not running.')}return}
  if(a==='run'){if(o.l==='html'){openPreview(o.c);return}
   if(!confirm('Run this Python script on your phone now? Only run code you understand.'))return;note(i,'Running...');
   try{const r=await fetch('/api/code/run',{method:'POST',headers:hdr(),body:JSON.stringify({code:o.c})}),d=await r.json();note(i,d.error?d.error:(d.out||'(no output)')+(d.timeout?'\n[stopped after 20 seconds]':'')+(d.code?'\n[exit code '+d.code+']':''))}catch(e){note(i,'Server is not running.')}}};
 function reveal(m){if(!m.t||(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)){redraw();return}
  const w=m.t.split(/(\s+)/),step=Math.max(2,Math.ceil(w.length/120));let i=0;m.s='';redraw();
  const iv=setInterval(()=>{i+=step;m.s=w.slice(0,i).join('');if(i>=w.length){clearInterval(iv);delete m.s}redraw()},30)}
 redraw();
 /* chat tabs: every chat is saved on the server and comes back after a reload */
 const tokH=()=>({'Content-Type':'application/json','X-Xerox-Token':window.XT});
 function drawTabs(){const T=H('h-tabs');if(!T)return;
  T.innerHTML=chats.map(c=>'<button type="button" class="nt'+(c.id===cid?' on':'')+'" data-id="'+esc(c.id)+'"><span class="tt">'+esc(c.title)+'</span><span class="x" data-del="'+esc(c.id)+'">✕</span></button>').join('')+'<button type="button" class="nt pl" data-new="1" aria-label="new chat">+</button>';
  const on=T.querySelector('.on');if(on)try{T.scrollLeft=Math.max(0,on.offsetLeft-12)}catch(e){}}
 function adopt(d){if(!d||!d.ok)return false;chats=d.chats||chats;cid=d.active||cid;
  if(!LOGS[cid]){const v=(d.view||[]).map(m=>({r:m.r,t:m.t,k:m.k||'',img:m.img||''}));LOGS[cid]=v.length?v:[GREET()]}
  log=LOGS[cid];drawTabs();redraw();return true}
 async function cpost(path,body){const r=await fetch('/api/chats/'+path,{method:'POST',headers:tokH(),body:JSON.stringify(body||{})});return r.json()}
 async function loadChats(){try{const r=await fetch('/api/chats',{headers:tokH(),cache:'no-store'});adopt(await r.json())}catch(e){}}
 const pT={};
 function persist(id,now){if(!id)return;clearTimeout(pT[id]);const go=()=>{const L=LOGS[id];if(!L)return;
   fetch('/api/chats/save',{method:'POST',keepalive:true,headers:tokH(),body:JSON.stringify({id:id,view:L.map(m=>({r:m.r,t:m.t,k:m.k||'',img:m.img||''}))})}).then(r=>r.json()).then(d=>{if(d&&d.chats){chats=d.chats;drawTabs()}}).catch(()=>{})};
  if(now)go();else pT[id]=setTimeout(go,350)}
 document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='hidden')for(const id in pT){clearTimeout(pT[id]);persist(id,true)}});
 window.addEventListener('pagehide',()=>{for(const id in pT){clearTimeout(pT[id]);persist(id,true)}});
 H('h-tabs').addEventListener('click',async e=>{const el=e.target,del=el.getAttribute&&el.getAttribute('data-del'),b=el.closest?el.closest('button'):null;if(!b)return;
  try{
   if(b.getAttribute('data-new')){const d=await cpost('new');adopt(d);return}
   if(del){if(!confirm('Delete this chat? It cannot be brought back.'))return;delete LOGS[del];adopt(await cpost('delete',{id:del}));return}
   const id=b.getAttribute('data-id');
   if(id===cid){const t=prompt('Rename this chat:',(chats.find(c=>c.id===id)||{}).title||'');if(t&&t.trim())adopt(await cpost('rename',{id:id,title:t.trim()}));return}
   adopt(await cpost('switch',{id:id}))
  }catch(x){alert('Server is not running.')}});
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',loadChats);else loadChats();
 let voices=[],voiceName=store.get('hud_voice','');
 function vname(){return voiceName?voiceName.replace(/^(Google|Microsoft)\s+/i,'').slice(0,16):'default'}
 function loadVoices(){if(!window.speechSynthesis)return;voices=(speechSynthesis.getVoices()||[]).filter(v=>/^en/i.test(v.lang));
  if(!voiceName&&voices.length){voiceName=(voices.find(v=>/natural|neural|online/i.test(v.name))||voices.find(v=>/google/i.test(v.name))||voices.find(v=>v.default)||voices[0]).name}
  H('h-voice').textContent='voice: '+vname()}
 if(window.speechSynthesis){speechSynthesis.onvoiceschanged=loadVoices;loadVoices()}
 H('h-voice').onclick=()=>{if(!voices.length){loadVoices();if(!voices.length){alert('No English voices found. Install one in Android Settings > Text-to-speech.');return}}
  const i=(voices.findIndex(v=>v.name===voiceName)+1)%voices.length;voiceName=voices[i].name;store.set('hud_voice',voiceName);H('h-voice').textContent='voice: '+vname();
  const was=vox;vox=true;speak('Hello Matthew, this is my voice.');vox=was}
 function clean(t){return t.replace(/```[\s\S]*?```/g,' code block ').replace(/https?:\/\/\S+/g,' link ').replace(/[*_#`>~]/g,'').replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/gu,'')}
 /* speech queue: XEROX starts talking after the first sentence, while the rest of the answer is still being written */
 const SQ={q:[],buf:'',code:false,busy:false,ended:true,done:true,gen:0,first:true,tm:null};let convoNext=false;
 function sqStop(){SQ.gen++;SQ.q=[];SQ.buf='';SQ.busy=false;SQ.ended=true;SQ.done=true;clearTimeout(SQ.tm);try{if(window.speechSynthesis)speechSynthesis.cancel()}catch(e){}}
 function sqStart(){sqStop();SQ.ended=false;SQ.done=false;SQ.code=false;SQ.first=true}
 function sqPush(s){const c=clean(s).trim();if(c.replace(/[^\p{L}\p{N}]/gu,'').length<1)return;SQ.q.push(c);SQ.first=false;sqPump()}
 function sqCut(force){const b=SQ.buf,re=/[.!?]+["')\]]*(?=\s)|\n+/g,min=SQ.first?4:14;let from=0,m;
  while((m=re.exec(b))){const end=m.index+m[0].length,s=b.slice(from,end).trim();if(s.length>=min){sqPush(s);from=end}}
  let rest=b.slice(from);
  if(SQ.first&&!force){const k=rest.search(/[,;:]\s/);if(k>=24){sqPush(rest.slice(0,k+1));rest=rest.slice(k+1)}}
  if(force&&rest.trim()){sqPush(rest);rest=''}
  SQ.buf=rest}
 function sqFeed(d){d.split('```').forEach((p,i)=>{if(i>0){SQ.code=!SQ.code;if(SQ.code)sqCut(true);else SQ.buf+=' The code is in the chat. '}if(!SQ.code)SQ.buf+=p});sqCut(false)}
 function sqEnd(){sqCut(true);SQ.ended=true;sqPump()}
 function sqFinish(){if(SQ.done)return;SQ.done=true;if(state==='speaking'||state==='thinking')setState('idle');
  if(wake){if(convoNext){convoNext=false;convoOpen()}else setTimeout(wakeStart,150)}else convoNext=false}
 function sqPump(){if(SQ.busy)return;
  if(!SQ.q.length){if(SQ.ended)sqFinish();return}
  const text=SQ.q.shift(),g=SQ.gen;if(window.sbShow)window.sbShow(text);setState('speaking');SQ.busy=true;
  const next=()=>{if(g!==SQ.gen)return;SQ.busy=false;sqPump()};
  if(!vox||!window.speechSynthesis){SQ.tm=setTimeout(next,Math.min(1500,300+text.length*25));return}
  try{const u=new SpeechSynthesisUtterance(text);u.lang='en-US';u.rate=1;const vv=voices.find(x=>x.name===voiceName);if(vv){u.voice=vv;u.lang=vv.lang}
   let d=false;const fin=()=>{if(d)return;d=true;clearTimeout(SQ.tm);next()};u.onend=fin;u.onerror=fin;
   SQ.tm=setTimeout(fin,Math.max(4000,text.length*140));speechSynthesis.speak(u)}catch(e){next()}}
 function speak(t){sqStart();sqFeed(t);sqEnd()}
 async function readStream(r,L){const m={r:'b',t:'',k:'',img:''};L.push(m);sqStart();let buf='',full='',lastP=0;
  const paint=(f)=>{const n=Date.now();if(L===log&&(f||n-lastP>90)){lastP=n;redraw()}};
  try{const rd=r.body.getReader(),dec=new TextDecoder();
   for(;;){const x=await rd.read();if(x.done)break;buf+=dec.decode(x.value,{stream:true});let i;
    while((i=buf.indexOf('\n'))>=0){const ln=buf.slice(0,i).trim();buf=buf.slice(i+1);if(!ln)continue;let j;try{j=JSON.parse(ln)}catch(e){continue}
     if(j.d){full+=j.d;m.t=full;sqFeed(j.d);paint(false)}
     if(j.end&&j.full)full=j.full}}
  }catch(e){if(!full){full='The connection dropped. Try again.';sqFeed(full)}}
  m.t=full;if(L.length>LOGMAX)L.splice(0,L.length-LOGMAX);paint(true);sqEnd();return full}
 async function send(t,o){const img=window.takeImg?window.takeImg():null;t=(t||'').trim()||(img?'Read this image':'');if(!t)return;const myc=cid,L=log;L.push({r:'u',t:(img?'[image] ':'')+t});redraw();persist(myc);setState('thinking');convoNext=!!(o&&o.voice);
  let tc=null;if(!img&&/^\s*(task|project)\s*[:\-]/i.test(t))tc=await window.taskChat(t);
  let vc=null;if(!img&&tc===null&&/^\s*(make\s+(a\s+)?)?video\s*[:\-]\s*\S/i.test(t))vc=window.vmStart?window.vmStart(t.replace(/^\s*(make\s+(a\s+)?)?video\s*[:\-]\s*/i,'')):'The video maker is not ready yet, reload the page.';
  const ac=(img||tc!==null||vc!==null)?null:appCmd(t),al=(ac||img||tc!==null||vc!==null)?null:alarmCmd(t);let a,im='',streamed=false;
  if(tc!==null){a=tc}
  else if(vc!==null){a=vc}
  else if(ac){a=ac.m}
  else if(al){a=al.m}
  else try{const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({msg:t,image:img,chat:myc,stream:!img,voice:!!(o&&o.voice),geo:window.GEO||null,history:L.slice(0,-1).slice(-10).map(m=>({r:m.r,t:m.t}))})});
   if(!img&&(r.headers.get('content-type')||'').indexOf('ndjson')>=0&&r.body&&r.body.getReader){streamed=true;a=await readStream(r,L)}
   else{const d=await r.json();a=d.reply;im=d.image||''}}catch(x){a='Server is not running. Run xerox.py in Pydroid 3.'}
  if(streamed){persist(myc);if(L!==log)drawTabs();return}
  L.push({r:'b',t:a,k:(ac&&ac.l)||'',img:im});if(L.length>LOGMAX)L.splice(0,L.length-LOGMAX);persist(myc);if(L===log)reveal(L[L.length-1]);else drawTabs();speak(a);if(ac&&ac.l)go(ac.l);if((im||(ac&&ac.l))&&window.sbHide)window.sbHide()}
 H('h-form').addEventListener('submit',e=>{e.preventDefault();const v=H('h-in').value;H('h-in').value='';send(v)});
 H('h-chips').addEventListener('click',e=>{const q=e.target.getAttribute&&e.target.getAttribute('data-q');if(q)send(q)});
 H('h-vox').onclick=()=>{vox=!vox;store.set('hud_vox',vox?'1':'0');vlab();if(!vox&&window.speechSynthesis)speechSynthesis.cancel()};
 H('h-mic').onclick=()=>{const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!SR){alert('Voice input is not supported in this browser.');return}
  wakeStop();
  if(state==='listening'&&rec){rec.stop();return}
  try{if(window.speechSynthesis)speechSynthesis.cancel();rec=new SR();rec.lang='en-US';rec.interimResults=false;
   rec.onstart=()=>setState('listening');
   rec.onresult=e=>send(e.results[0][0].transcript,{voice:true});
   rec.onerror=e=>{setState('idle');if(e.error==='not-allowed')alert('Allow the microphone for Chrome, then try again.')};
   rec.onend=()=>{if(state==='listening')setState('idle')};
   rec.start()}catch(x){setState('idle')}};
 /* wake-up: say "Hey XEROX" and then your request (works while XEROX is open on screen) */
 let wake=store.get('hud_wake','0')==='1',wrec=null,wOn=false,wmode='wait',wT=null,eT=null,wLock=null,wDelay=250;const ENDPOINT=900,CONVO_MS=12000;
 const WAKE_RE=/\b(?:(?:hey|hay|hi|hello|ok|okay)[\s,]+)?(?:xerox|zerox|xerrox)\b[\s,.:;!?-]*|\b(?:hey|hay|hi|hello|ok|okay)[\s,]+(?:xeros|zeros|xerus|x\s?rocks?|x-?rox|ex\s?rocks?|zero\s?x|zero\s?ex|sirocks?|cirrus|serox|zirox)\b[\s,.:;!?-]*/i;
 function wlab(){H('h-wake').textContent='wake: '+(wake?'on':'off')}
 function wakeStop(){clearTimeout(wT);clearTimeout(eT);if(wmode==='cmd'&&state==='listening')setState('idle');wmode='wait';if(wrec){const r=wrec;wrec=null;wOn=false;r.onresult=r.onend=r.onerror=null;try{r.abort()}catch(e){}}}
 function wakeFinish(c){wakeStop();if(!document.querySelector('.win.open')&&$('lock').classList.contains('up'))openApp('holo');send(c,{voice:true})}
 function armCmd(ms){clearTimeout(wT);wT=setTimeout(()=>{wmode='wait';if(state==='listening')setState('idle')},ms||9000)}
 function wakeCmd(c){if(/^(stop|cancel|never ?mind|quiet|be quiet|that'?s all|thank you|thanks|goodbye|bye|ok|okay)[\s.!?]*$/i.test(c)){wakeStop();sqStop();setState('idle');setTimeout(wakeStart,200);return}wakeFinish(c)}
 function convoOpen(){if(!wake)return;wmode='cmd';setState('listening');armCmd(CONVO_MS);wakeStart();setTimeout(wakeStart,300)}
 function wakeStart(){const SR=window.SpeechRecognition||window.webkitSpeechRecognition;if(!wake||wOn||!SR)return;
  if(!(state==='idle'||(wmode==='cmd'&&state==='listening'))||(window.speechSynthesis&&speechSynthesis.speaking))return;
  try{const r=new SR();r.lang='en-US';r.continuous=true;r.interimResults=true;wrec=r;wOn=true;
   r.onresult=e=>{if(wrec!==r)return;for(let i=e.resultIndex;i<e.results.length;i++){const tx=e.results[i][0].transcript,fin=e.results[i].isFinal,m=tx.match(WAKE_RE);wDelay=250;if(window.sbHeard)window.sbHeard(tx);
     if(wmode==='wait'&&m){wmode='cmd';beep();setState('listening');armCmd()}
     if(wmode==='cmd'){const c=(m?tx.replace(WAKE_RE,' '):tx).replace(/\s+/g,' ').trim();
      if(c.length>1){armCmd(CONVO_MS);clearTimeout(eT);if(fin){wakeCmd(c);return}eT=setTimeout(()=>{if(wrec===r&&wmode==='cmd')wakeCmd(c)},ENDPOINT)}}}};
   r.onerror=e=>{if(wrec!==r)return;if(e.error!=='no-speech'&&e.error!=='aborted'){wDelay=3000;if(window.sbHeard)window.sbHeard('mic: '+e.error)}if(e.error==='not-allowed'||e.error==='service-not-allowed'){wake=false;store.set('hud_wake','0');wlab();wakeStop();keepAwake(false);alert('Allow the microphone for Chrome to use wake-up.')}};
   r.onend=()=>{if(wrec===r){wrec=null;wOn=false;setTimeout(wakeStart,wDelay)}};
   r.start()}catch(x){wOn=false;wrec=null}}
 async function keepAwake(on){try{if(on&&navigator.wakeLock&&!wLock){wLock=await navigator.wakeLock.request('screen');wLock.onrelease=()=>{wLock=null}}else if(!on&&wLock){await wLock.release();wLock=null}}catch(e){}}
 document.addEventListener('visibilitychange',()=>{if(!document.hidden&&wake)keepAwake(true)});
 setInterval(()=>{if(!wake)return;const busy=state==='thinking'||state==='speaking'||(window.speechSynthesis&&speechSynthesis.speaking);if(busy&&wOn)wakeStop();else if(!busy&&!wOn&&(state==='idle'||(wmode==='cmd'&&state==='listening')))wakeStart()},1500);
 H('h-wake').onclick=()=>{wake=!wake;store.set('hud_wake',wake?'1':'0');wlab();if(wake){wakeStart();keepAwake(true)}else{wakeStop();keepAwake(false)}};
 wlab();if(wake)keepAwake(true);
 window.hudState=()=>state;
 window.hudGreet=function(t){const bt=battery?' Battery is at '+Math.round(battery.level*100)+' percent'+(battery.charging?' and charging':'')+'.':'';const a=t+bt;
  log.push({r:'b',t:a,k:'',img:''});if(log.length>40)log.splice(0,log.length-40);reveal(log[log.length-1]);speak(a);if(window.gtoast)window.gtoast(a)};
 window.hudWakeOn=()=>{if(!wake){wake=true;store.set('hud_wake','1');wlab()}wakeStart();keepAwake(true)};
 H('h-sb').onclick=()=>window.sbOpen();
 document.addEventListener('pointerdown',()=>{if(wake){keepAwake(true);wakeStart()}},{once:true});
 if(navigator.getBattery)navigator.getBattery().then(b=>{battery=b}).catch(()=>{});
 function ring(id,nid,f,label){const c=2*Math.PI*20,el=H(id);el.style.strokeDasharray=c;el.style.strokeDashoffset=c*(1-Math.max(0,Math.min(1,f)));H(nid).textContent=label}
 setInterval(()=>{const up=(Date.now()-t0)/1000;
  ring('h-r1','h-n1',battery?battery.level:0,battery?Math.round(battery.level*100)+'%':'N/A');
  ring('h-r2','h-n2',fps/60,String(fps));ring('h-r3','h-n3',(up%60)/60,Math.floor(up/60)+'m')},1000);
 /* orb */
 const orb=H('h-orb'),oc=orb.getContext('2d'),wave=H('h-wave'),wc=wave.getContext('2d'),dpr=Math.min(window.devicePixelRatio||1,2);
 let W=0,Ht=0,FN='#8be9fd',CM='#6272a4';
 function fit(){W=orb.clientWidth;Ht=orb.clientHeight;orb.width=W*dpr;orb.height=Ht*dpr;oc.setTransform(dpr,0,0,dpr,0,0);wave.width=wave.clientWidth*dpr;wave.height=wave.clientHeight*dpr;wc.setTransform(dpr,0,0,dpr,0,0)}
 const reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;let n=0;
 function frame(ts){requestAnimationFrame(frame);
  if(!win.classList.contains('open')){if(state==='listening'&&rec){try{rec.stop()}catch(e){}}if(state!=='idle')setState('idle');lastF=ts;frames=0;return}
  if(orb.clientWidth!==W||orb.clientHeight!==Ht)fit();if(!W||!Ht)return;
  if(n++%60===0){const s=getComputedStyle(document.documentElement);FN=s.getPropertyValue('--fn').trim()||FN;CM=s.getPropertyValue('--cm').trim()||CM}
  let target={idle:.18,listening:.5,thinking:.35,speaking:.9}[state];
  if(state==='speaking')target*=.6+.4*Math.abs(Math.sin(ts/130)*Math.cos(ts/310));
  amp+=(target-amp)*.08;const spin=reduce?0:ts/1000,cx=W/2,cy=Ht/2+16,R=Math.min(W,Ht)*.36;
  oc.clearRect(0,0,W,Ht);
  const g=oc.createRadialGradient(cx,cy,R*.2,cx,cy,R*1.1);g.addColorStop(0,FN+'22');g.addColorStop(1,FN+'00');oc.fillStyle=g;oc.fillRect(0,0,W,Ht);
  oc.save();oc.translate(cx,cy);oc.rotate(spin*(state==='thinking'?1.2:.15));oc.strokeStyle=CM;oc.lineWidth=1.5;
  for(let i=0;i<90;i++){const a=i/90*Math.PI*2,l=i%5===0?8:4;oc.beginPath();oc.moveTo(Math.cos(a)*R,Math.sin(a)*R);oc.lineTo(Math.cos(a)*(R-l),Math.sin(a)*(R-l));oc.stroke()}
  oc.restore();
  for(let k=0;k<4;k++){oc.beginPath();const base=R*(.52+k*.07);
   for(let j=0;j<=120;j++){const th=j/120*Math.PI*2,wob=Math.sin(th*(3+k)+spin*(1.4+k*.5))*.035+Math.sin(th*(7-k)-spin*2)*.02,rr=base*(1+wob*(.4+amp*2.2)),x=cx+Math.cos(th)*rr,y=cy+Math.sin(th)*rr;j?oc.lineTo(x,y):oc.moveTo(x,y)}
   oc.closePath();oc.strokeStyle=FN;oc.globalAlpha=.9-k*.2;oc.lineWidth=3-k*.5;oc.shadowColor=FN;oc.shadowBlur=6+amp*12;oc.stroke()}
  oc.globalAlpha=1;oc.shadowBlur=0;
  const ww=wave.clientWidth,wh=wave.clientHeight,bars=36;wc.clearRect(0,0,ww,wh);wc.fillStyle=FN;
  for(let b=0;b<bars;b++){const h=2+(wh-2)*Math.min(1,amp*(.35+.65*Math.abs(Math.sin(b*.7+ts/120*(state==='idle'?.2:1)))));wc.fillRect(b*(ww/bars)+1,(wh-h)/2,Math.max(1,ww/bars-3),h)}
  frames++;if(ts-lastF>1000){fps=Math.round(frames*1000/(ts-lastF));frames=0;lastF=ts}}
 requestAnimationFrame(frame);
})();
try{xboot('2')}catch(e){}
</script>
<script>
/* GPS: asks Chrome for your location and keeps window.GEO fresh while XEROX is open. */
/* Photos: shrink the picked image to 1024 px (saves data) and keep it until the next message is sent. */
/* Image viewer: full screen inside XEROX. save() stamps XEROX in the bottom-left corner of the saved file. */
window.imgOpen=function(u){window._imgv=u;document.getElementById('imgv-img').src=u;document.getElementById('imgv').classList.add('open')};
window.imgClose=function(){document.getElementById('imgv').classList.remove('open');document.getElementById('imgv-img').removeAttribute('src')};
window.imgSave=function(){const u=window._imgv;if(!u)return;const im=new Image();im.crossOrigin='anonymous';
 im.onload=()=>{try{const c=document.createElement('canvas');c.width=im.naturalWidth;c.height=im.naturalHeight;const x=c.getContext('2d');x.drawImage(im,0,0);
  const s=Math.max(16,Math.round(c.width/34)),pad=Math.round(s*.7),t='XEROX';x.font='700 '+s+'px "JetBrains Mono",ui-monospace,monospace';const w=x.measureText(t).width;
  x.fillStyle='rgba(0,0,0,.55)';x.fillRect(pad,c.height-pad-s*1.6,w+s,s*1.6);x.fillStyle='#fff';x.textBaseline='middle';x.fillText(t,pad+s/2,c.height-pad-s*.8);
  c.toBlob(b=>{if(!b){alert('Could not save this image.');return}const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='xerox-'+Date.now()+'.png';document.body.appendChild(a);a.click();a.remove()},'image/png')}catch(e){alert('Could not save this image. Press and hold the picture, then choose Download image.')}};
 im.onerror=()=>alert('Could not save with the XEROX stamp. Press and hold the picture, then choose Download image.');im.src=u};
document.addEventListener('keydown',e=>{if(e.key==='Escape')window.imgClose()});
/* browser.py: shows /browse (reader view) in a frame, keeps the address bar in sync. */
(function(){
 const F=document.getElementById('bframe'),U=document.getElementById('burl');let curUrl='',prevWin=null;
 function norm(t){t=t.trim();if(!t)return'';if(/^https?:\/\//i.test(t))return t;if(/^[^\s\/]+\.[a-z]{2,}(\/\S*)?$/i.test(t))return'https://'+t;return'https://html.duckduckgo.com/html/?q='+encodeURIComponent(t)}
 function nav(t){const u=norm(t);if(!u)return;curUrl=u;U.value=u;F.src='/browse?url='+encodeURIComponent(u)}
 window.openBrowse=function(u){const w=document.getElementById('a-browse');if(!w.classList.contains('open')){prevWin=(typeof cur!=='undefined'&&cur&&cur!==w)?cur:null;openApp('browse')}nav(u);return false};
 window.closeBrowse=function(){document.getElementById('a-browse').classList.remove('open');try{cur=prevWin}catch(e){}prevWin=null};
 F.addEventListener('load',()=>{try{const p=new URL(F.contentWindow.location.href).searchParams.get('url');if(p){curUrl=p;U.value=p}}catch(e){}});
 document.getElementById('bgo').onclick=()=>nav(U.value);
 U.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();nav(U.value)}});
 document.getElementById('br').onclick=()=>{try{F.contentWindow.location.reload()}catch(e){nav(curUrl)}};
 document.getElementById('bb').onclick=()=>{try{F.contentWindow.history.back()}catch(e){}};
 document.getElementById('bx').onclick=()=>{if(curUrl)window.open(curUrl,'_blank')};
})();
window.XT='__XTOKEN__';
/* preview.html: runs a web page the AI wrote in a locked frame (it cannot touch XEROX or your saved data). */
(function(){let prevP=null;
 window.openPreview=function(html){const w=document.getElementById('a-preview');if(!w.classList.contains('open')){prevP=(typeof cur!=='undefined'&&cur&&cur!==w)?cur:null;openApp('preview')}const f=document.getElementById('pframe');f.removeAttribute('src');f.srcdoc=html};
 window.openPreviewUrl=function(u){const w=document.getElementById('a-preview');if(!w.classList.contains('open')){prevP=(typeof cur!=='undefined'&&cur&&cur!==w)?cur:null;openApp('preview')}const f=document.getElementById('pframe');f.removeAttribute('srcdoc');f.src=u};
 window.closePreview=function(){document.getElementById('a-preview').classList.remove('open');{const f=document.getElementById('pframe');f.srcdoc='';f.removeAttribute('src')}try{cur=prevP}catch(e){}prevP=null};
})();
/* ---- greeting: once per server start ---- */
(function(){let busy=false,tm=null;
 window.gtoast=function(t){const g=$('gt');g.innerHTML='<b>XEROX</b>'+esc(t);g.classList.add('show');clearTimeout(tm);tm=setTimeout(()=>g.classList.remove('show'),9000)};
 $('gt').addEventListener('pointerdown',()=>$('gt').classList.remove('show'));
 window.greetCheck=async function(){if(busy||!window.hudGreet)return;busy=true;
  try{const r=await fetch('/api/hello',{cache:'no-store'}),d=await r.json();if(store.get('greeted','')===d.boot)return;store.set('greeted',d.boot);window.hudGreet(d.text)}catch(e){}finally{busy=false}};
 document.addEventListener('pointerdown',()=>setTimeout(window.greetCheck,150),{once:true});
})();
/* ---- standby: the XEROX AI orb on a black screen, waits for "Hey XEROX" ---- */
(function(){const el=$('standby'),tx=$('sb-t'),clk=$('sb-c'),dd=$('sb-d'),st=$('sb-st'),cv=$('sb-orb'),cx=cv.getContext('2d'),S=420;let iv=null,raf=0;
 cv.width=cv.height=S;const NAMES={idle:'STANDBY',listening:'LISTENING',thinking:'THINKING',speaking:'SPEAKING'};
 function frame(){if(!el.classList.contains('show')){raf=0;return}const o=$('h-orb');
  if(o&&o.width&&o.height){cx.clearRect(0,0,S,S);const q=Math.min(o.width,o.height);cx.drawImage(o,(o.width-q)/2,(o.height-q)/2,q,q,0,0,S,S)}
  raf=requestAnimationFrame(frame)}
 window.sbHeard=function(t){if(el.classList.contains('show'))dd.textContent='heard: '+String(t).slice(0,60)};
 window.sbShow=function(t){if(!el.classList.contains('show'))return;const s=String(t||'').replace(/```[\s\S]*?```/g,' (code) ').replace(/\s+/g,' ').trim();tx.textContent=s.length>180?s.slice(0,177)+'...':s};
 window.sbHide=function(){el.classList.remove('show','on');clearInterval(iv);iv=null;cancelAnimationFrame(raf);raf=0};
 window.sbOpen=function(){if(window.hudWakeOn)window.hudWakeOn();tx.textContent='Say "Hey XEROX"';dd.textContent='';el.classList.add('show');
  const tick=()=>{const s=window.hudState?window.hudState():'idle';clk.textContent=new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});st.textContent=NAMES[s]||'STANDBY';el.classList.toggle('on',s==='listening')};
  tick();clearInterval(iv);iv=setInterval(tick,400);if(!raf)raf=requestAnimationFrame(frame)};
 el.addEventListener('pointerdown',window.sbHide);
})();
/* ---- server watch: loud alarm + warning if the Pydroid server stops ---- */
(function(){let fails=0,down=false,muted=false,sT=null;const bar=$('srvbar'),txt=$('srvtxt'),title=document.title;
 function siren(){if(muted)return;try{if(actx){const t=actx.currentTime;[0,.3,.6,.9].forEach((d,i)=>{const o=actx.createOscillator(),g=actx.createGain();o.type='sawtooth';o.frequency.value=i%2?660:990;g.gain.value=.25;o.connect(g);g.connect(actx.destination);o.start(t+d);o.stop(t+d+.28)})}}catch(e){}
  try{navigator.vibrate&&navigator.vibrate([300,150,300])}catch(e){}}
 function notify(){try{if(window.Notification&&Notification.permission==='granted'&&navigator.serviceWorker)navigator.serviceWorker.ready.then(r=>r.showNotification('XEROX server is OFFLINE',{body:'Open Pydroid 3 and run xerox.py again.',requireInteraction:true,vibrate:[300,150,300],tag:'xerox-down'}))}catch(e){}}
 function setDown(){down=true;muted=false;bar.className='bad show';txt.innerHTML='<strong>SERVER OFFLINE</strong><br>Open Pydroid 3 and run xerox.py again.';$('srvmute').style.display='';document.title='⚠ SERVER OFFLINE';siren();sT=setInterval(siren,2200);notify()}
 function setUp(){down=false;clearInterval(sT);bar.className='ok show';txt.innerHTML='<strong>Server is back.</strong>';$('srvmute').style.display='none';document.title=title;setTimeout(()=>{if(!down)bar.className=''},3500);if(window.greetCheck)setTimeout(window.greetCheck,1500)}
 $('srvmute').onclick=()=>{muted=true;clearInterval(sT);$('srvmute').style.display='none'};
 async function ping(){try{const c=new AbortController(),to=setTimeout(()=>c.abort(),4000);const r=await fetch('/api/ping',{cache:'no-store',signal:c.signal});clearTimeout(to);if(!r.ok)throw 0;fails=0;if(down)setUp()}catch(e){if(++fails>=2&&!down)setDown()}}
 setInterval(ping,4000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)ping()});window.addEventListener('offline',ping);
 document.addEventListener('pointerdown',()=>{try{if(window.Notification&&Notification.permission==='default')Notification.requestPermission()}catch(e){}},{once:true});
})();
/* ---- tasks.py: to-do list, coding jobs and big projects (tabs + full-screen detail) ---- */
(function(){let tasks=[],prev={},tab=store.get('t_tab','active'),openId=null,lastSig='';
 const L=()=>$('t-list'),PERMIT='XEROX will write Python code and run it on your phone to do this job, and fix it if there is an error. It can run for up to 30 minutes and you can stop it any time. Allow?',
  PERMIT_P='XEROX will plan the project, write the files into a new folder, and run the Python checks it creates on your phone, fixing errors as it goes. This can take 10 to 30 minutes and uses many AI requests. You can stop it any time. Allow?';
 const TABS=[['active','active'],['done','completed'],['failed','failed']],EMPTY={active:'Nothing active. Type a to-do, a coding job, or a big project.',done:'No completed tasks yet.',failed:'Nothing failed.'},
  PH={planning:'planning the project',writing:'AI is writing the files',testing:'testing the code',fixing:'fixing an error'},ICON={done:'✓',running:'…',failed:'✗',pending:'○'};
 const hd=()=>({'Content-Type':'application/json','X-Xerox-Token':window.XT});
 async function post(u,d){const r=await fetch(u,{method:'POST',headers:hd(),body:JSON.stringify(d)});return r.json()}
 function fmt(s){s=Math.max(0,Math.floor(s));return s>=3600?Math.floor(s/3600)+'h '+Math.floor(s%3600/60)+'m':s>=60?Math.floor(s/60)+'m '+(s%60)+'s':s+'s'}
 const grp=t=>t.status==='failed'?'failed':t.status==='done'?'done':'active';
 const live=t=>t.kind==='project'?((t.livebox&&t.livebox.out)||''):(((t.steps||[]).slice(-1)[0]||{}).out||'');
 function meta(t){const st=t.status,steps=t.steps||[],el=fmt(Date.now()/1000-(t.started||Date.now()/1000));
  if(t.kind==='project'){const n=(t.plan||[]).length;return 'project · '+(st==='running'?(PH[t.phase]||'working')+(n?' · step '+(t.step||1)+' of '+n:'')+' · '+el:st)+(n&&st!=='running'?' · '+(t.files||[]).length+' files':'')}
  const job=t.kind==='job';
  return (job?'job':'to-do')+' · '+(st==='running'?(t.phase==='writing'?'AI is writing the code':'running the code')+' · try '+(t.try||1)+' of '+(t.max||3)+' · '+el:st)+(job&&steps.length&&st!=='running'?' · '+steps.length+(steps.length>1?' tries':' try'):'')}
 function btns(t,small){const st=t.status;let h='';
  if(t.kind!=='todo'){if(st==='running')h+='<button type="button" onclick="tkStop('+t.id+')">stop</button>';else h+='<button type="button" onclick="tkRun('+t.id+')">'+(st==='done'||st==='failed'?'run again':'start')+'</button>';
   if(small)h+='<button type="button" onclick="tkOpen('+t.id+')">open</button>';
   if(!small&&t.entry&&st==='done')h+='<button type="button" onclick="tkPreview('+t.id+')">preview</button>'}
  else h+='<button type="button" onclick="tkDone('+t.id+')">'+(st==='done'?'undo':'done')+'</button>';
  if(st!=='running')h+='<button type="button" onclick="tkDel('+t.id+')">delete</button>';return h}
 const plan=t=>'<div class="plan">'+(t.plan||[]).map(s=>'<div class="ps ps-'+s.status+'">'+ICON[s.status]+' '+esc(s.title)+'</div>').join('')+'</div>';
 function drawTabs(){const n={active:0,done:0,failed:0};tasks.forEach(t=>n[grp(t)]++);
  $('t-tabs').innerHTML=TABS.map(x=>'<button type="button" class="'+(tab===x[0]?'on':'')+'" data-t="'+x[0]+'" onclick="tkTab(this.dataset.t)">'+x[1]+' ('+n[x[0]]+')</button>').join('')}
 function drawList(){const el=L(),rows=tasks.filter(t=>grp(t)===tab);
  if(!rows.length){el.innerHTML='<p class="tm">'+EMPTY[tab]+'</p>';return}
  el.innerHTML=rows.map(t=>{let h='<div class="ti s-'+t.status+'"><div class="tt" onclick="tkOpen('+t.id+')">'+esc(t.text)+'</div><div class="tm">'+meta(t)+'</div>';
   if(t.kind==='project'){if((t.plan||[]).length)h+=plan(t)}
   else{const o=live(t).trim();if(t.kind==='job'&&o)h+='<pre class="cout" onclick="tkOpen('+t.id+')">'+esc(o.split('\n').slice(-3).join('\n'))+'</pre>'}
   return h+'<div class="tb">'+btns(t,true)+'</div></div>'}).join('')}
 function drawDetail(){const dt=$('t-detail'),t=tasks.find(x=>x.id===openId);
  if(!t){dt.classList.remove('show');openId=null;lastSig='';return}
  const steps=t.steps||[],last=steps[steps.length-1],o=live(t),sig=[t.status,t.phase,t.try,t.step,steps.length,o.length,(t.files||[]).length,(t.plan||[]).map(s=>s.status+(s.note||'').length).join('')].join('|');
  if(sig===lastSig){const m=$('td-meta');if(m)m.textContent=meta(t);return}
  lastSig=sig;$('td-ti').textContent=({job:'job',project:'project',todo:'to-do'}[t.kind]||'task')+' #'+t.id;
  let h='<div class="tt">'+esc(t.text)+'</div><div class="tm" id="td-meta">'+meta(t)+'</div>';
  if(t.made)h+='<div class="tm">added '+esc(t.made)+'</div>';
  if(t.note)h+='<div class="tm">'+esc(t.note)+'</div>';
  if(t.kind==='project'){
   if((t.plan||[]).length){h+='<div class="tm">PLAN</div>'+plan(t);(t.plan||[]).forEach((s,i)=>{if(s.note)h+='<div class="tm">step '+(i+1)+': '+esc(s.note)+'</div>'})}
   if(o)h+='<div class="tm">'+(t.status==='running'?'LIVE OUTPUT':'LAST CHECK OUTPUT')+'</div><pre class="dp '+(t.status==='failed'?'err':'cout')+'">'+esc(o)+'</pre>';
   if((t.files||[]).length){h+='<div class="tm">FILES (tap to read) · folder xerox_projects/'+esc(t.folder||'')+'</div><div class="tb" style="flex-wrap:wrap">'+t.files.map((f,i)=>'<button type="button" data-f="'+i+'" onclick="tkFile('+t.id+',this.dataset.f)">'+esc(f)+'</button>').join('')+'</div>'}}
  else if(last){h+='<div class="tm">OUTPUT (try '+steps.length+')</div><pre class="dp '+(t.status==='failed'?'err':'cout')+'">'+esc((last.out||'(no output yet)')+(last.timeout?'\n[stopped: ran too long]':''))+'</pre>';
   h+='<div class="tm">CODE (try '+steps.length+')</div><pre class="dp">'+esc(last.code)+'</pre>';
   if(steps.length>1)h+='<details><summary>earlier tries ('+(steps.length-1)+')</summary>'+steps.slice(0,-1).map((s,i)=>'<div class="tm">try '+(i+1)+' · '+(s.timeout?'timed out':'error')+'</div><pre class="dp">'+esc(s.code)+'</pre><pre class="dp err">'+esc(s.out||'')+'</pre>').join('')+'</details>'}
  h+='<div class="tb">'+btns(t,false)+'</div>';$('td-body').innerHTML=h}
 function draw(){drawTabs();drawList();drawDetail()}
 async function load(){try{const r=await fetch('/api/tasks',{cache:'no-store'});tasks=(await r.json()).tasks||[];
   tasks.forEach(t=>{if(prev[t.id]==='running'&&t.status!=='running'){beep();setTimeout(beep,300);try{navigator.vibrate&&navigator.vibrate([200,100,200])}catch(e){}}prev[t.id]=t.status});draw()}
  catch(e){L().textContent='Server is not running.'}}
 window.tkLoad=load;
 window.tkTab=function(t){tab=t;store.set('t_tab',t);draw()};
 window.tkOpen=function(id){openId=id;lastSig='';drawDetail();$('t-detail').classList.add('show')};
 window.tkClose=function(){openId=null;lastSig='';$('t-detail').classList.remove('show')};
 let fileText='';
 window.tkFile=async function(id,i){const t=tasks.find(x=>x.id===id);if(!t)return;const f=(t.files||[])[+i];if(!f)return;
  $('tf-ti').textContent=f;$('tf-pre').textContent='Loading...';$('t-file').classList.add('show');
  try{const r=await fetch('/p/'+encodeURIComponent(t.folder)+'/'+f.split('/').map(encodeURIComponent).join('/')+'?raw=1',{cache:'no-store'});fileText=await r.text();$('tf-pre').textContent=fileText}catch(e){fileText='';$('tf-pre').textContent='Could not load the file.'}};
 window.tkFileClose=function(){$('t-file').classList.remove('show')};
 $('tf-copy').onclick=async()=>{try{await navigator.clipboard.writeText(fileText);$('tf-copy').textContent='copied';setTimeout(()=>{$('tf-copy').textContent='copy'},1500)}catch(e){}};
 window.tkPreview=function(id){const t=tasks.find(x=>x.id===id);if(t&&t.entry&&t.folder&&window.openPreviewUrl)window.openPreviewUrl('/p/'+encodeURIComponent(t.folder)+'/'+t.entry.split('/').map(encodeURIComponent).join('/'))};
 window.tkAdd=async function(kind){const i=$('t-in'),v=i.value.trim();if(!v)return;if(kind==='job'&&!confirm(PERMIT))return;if(kind==='project'&&!confirm(PERMIT_P))return;i.value='';tab='active';store.set('t_tab','active');
  try{const d=await post('/api/tasks/add',{text:v,kind:kind,start:kind!=='todo'});if(d.error)alert(d.error)}catch(e){alert('Server is not running.')}load()};
 window.tkRun=async function(id){const t=tasks.find(x=>x.id===id);if(!confirm(t&&t.kind==='project'?PERMIT_P:PERMIT))return;tab='active';try{const d=await post('/api/tasks/run',{id:id});if(d.error)alert(d.error)}catch(e){alert('Server is not running.')}load()};
 window.tkStop=async function(id){if(!confirm('Stop this now?'))return;try{await post('/api/tasks/stop',{id:id})}catch(e){}load()};
 window.tkDone=async function(id){try{await post('/api/tasks/toggle',{id:id})}catch(e){}load()};
 window.tkDel=async function(id){if(!confirm('Delete this from the list? Files it made stay in xerox_projects.'))return;try{await post('/api/tasks/delete',{id:id})}catch(e){}load()};
 $('t-in').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();tkAdd('todo')}});
 const FS=document.documentElement.requestFullscreen||document.documentElement.webkitRequestFullscreen,fb=$('t-full');
 if(!FS)fb.style.display='none';
 fb.onclick=()=>{try{if(document.fullscreenElement||document.webkitFullscreenElement)(document.exitFullscreen||document.webkitExitFullscreen).call(document);else FS.call(document.documentElement)}catch(e){}};
 document.addEventListener('fullscreenchange',()=>{fb.textContent=document.fullscreenElement?'exit full':'full'});
 window.taskChat=async function(t){const proj=/^\s*project/i.test(t),v=t.replace(/^\s*(task|project)\s*[:\-]\s*/i,'').trim();
  if(!v)return proj?'Say it like this: project: build a simple notes website with a search box':'Say it like this: task: write a script that prints the first 20 prime numbers';
  if(!confirm(proj?PERMIT_P:PERMIT))return 'Cancelled. I did not run anything.';
  try{const d=await post('/api/tasks/add',{text:v,kind:proj?'project':'job',start:true});if(d.error)return d.error;tab='active';
   return proj?'On it. I will plan the project, build it step by step into its own folder, test each step and fix errors. Open the tasks app to watch it live. You will hear a beep when it finishes.':'On it. I will write the code, run it, and fix any error (up to 6 tries, up to 30 minutes each). Open the tasks app to watch it live. You will hear a beep when it finishes.'}catch(e){return 'Server is not running.'}};
 setInterval(()=>{if($('a-tasks').classList.contains('open')||tasks.some(t=>t.status==='running'))load()},2000);setTimeout(load,1200);
})();
window.IMG=null;
function imgLabel(t){document.querySelectorAll('.imgbtn span').forEach(s=>{s.textContent=t})}
window.pickImg=function(inp){const f=inp.files&&inp.files[0];inp.value='';if(!f)return;
 const url=URL.createObjectURL(f),im=new Image();
 im.onload=()=>{const s=Math.min(1,1024/Math.max(im.width,im.height)),c=document.createElement('canvas');c.width=Math.round(im.width*s);c.height=Math.round(im.height*s);
  c.getContext('2d').drawImage(im,0,0,c.width,c.height);window.IMG=c.toDataURL('image/jpeg',.82);URL.revokeObjectURL(url);imgLabel('image ✓ (send)')};
 im.onerror=()=>{URL.revokeObjectURL(url);alert('Could not open that image.')};im.src=url};
window.takeImg=function(){const d=window.IMG;window.IMG=null;imgLabel('image');return d};
(function(){
 let started=false,blocked=false;window.GEO=null;
 function label(t){const e=document.getElementById('h-gps');if(e)e.textContent=t}
 function start(){if(started||blocked||!navigator.geolocation)return;started=true;label('GPS: waiting...');
  navigator.geolocation.watchPosition(p=>{window.GEO={lat:p.coords.latitude,lon:p.coords.longitude,acc:p.coords.accuracy,ts:Date.now()};label('GPS: ±'+Math.round(p.coords.accuracy)+' m')},
   e=>{if(e.code===1){blocked=true;started=false;window.GEO=null;label('GPS: blocked (tap to retry)')}else label('GPS: no signal')},
   {enableHighAccuracy:true,maximumAge:5000,timeout:30000})}
 document.addEventListener('pointerdown',start);
 document.getElementById('h-gps').addEventListener('click',()=>{blocked=false;start()});
 if(!navigator.geolocation)label('GPS: not supported');
})();

/* ---- video maker: AI script + pictures -> canvas animation -> recorded video file ---- */
(function(){
 const W=540,H=960,FPS=30,XF=.7,cv=document.createElement('canvas');cv.width=W;cv.height=H;const cx=cv.getContext('2d');
 let busy=false,abort=false,outUrl='',wl=null;
 const st=t=>{$('vm-st').textContent=t},sleep=ms=>new Promise(r=>setTimeout(r,ms)),hd=()=>({'Content-Type':'application/json','X-Xerox-Token':window.XT});
 function lines(t,max){const w=String(t).split(/\s+/),o=[];let c='';cx.font='bold 30px sans-serif';for(const x of w){const n=c?c+' '+x:x;if(cx.measureText(n).width>max&&c){o.push(c);c=x}else c=n}if(c)o.push(c);return o.slice(0,4)}
 function scene(s,t,a){cx.globalAlpha=a;
  if(s.img){const z=1+.14*t,sc=Math.max(W/s.img.width,H/s.img.height)*z,dw=s.img.width*sc,dh=s.img.height*sc,dir=s.dir;cx.drawImage(s.img,(W-dw)/2+dir*(t-.5)*(dw-W)*.6,(H-dh)/2+(t-.5)*(dh-H)*.3*-dir,dw,dh)}
  else{const g=cx.createLinearGradient(0,0,W,H);g.addColorStop(0,s.g[0]);g.addColorStop(1,s.g[1]);cx.fillStyle=g;cx.fillRect(0,0,W,H)}
  if(s.c){const L=lines(s.c,W-80),bh=L.length*40+30,y0=H-bh-70;cx.fillStyle='rgba(0,0,0,.55)';cx.fillRect(0,y0,W,bh);cx.fillStyle='#fff';cx.font='bold 30px sans-serif';cx.textAlign='center';L.forEach((l,i)=>cx.fillText(l,W/2,y0+40+i*40));cx.textAlign='start'}
  cx.globalAlpha=1}
 async function pic(p,seed){for(let i=0;i<3;i++){if(abort)return null;try{const r=await fetch('/api/video/img?w=576&h=1024&s='+(seed+i*13)+'&p='+encodeURIComponent(p),{headers:{'X-Xerox-Token':window.XT}});if(!r.ok)throw 0;return await createImageBitmap(await r.blob())}catch(e){await sleep(2000)}}return null}
 function mime(){const c=['video/mp4;codecs=avc1','video/webm;codecs=vp9','video/webm;codecs=vp8','video/webm'];for(const m of c)if(window.MediaRecorder&&MediaRecorder.isTypeSupported&&MediaRecorder.isTypeSupported(m))return m;return ''}
 async function make(prompt){
  if(busy)return;prompt=(prompt||'').trim();if(!prompt){st('Describe your video first.');return}
  if(!window.MediaRecorder||!cv.captureStream){st('This browser cannot record video. Use Chrome.');return}
  busy=true;abort=false;$('vm-go').style.display='none';$('vm-x').style.display='';$('vm-out').style.display='none';$('vm-dl').style.display='none';
  try{wl=navigator.wakeLock?await navigator.wakeLock.request('screen'):null}catch(e){}
  try{
   const n=+$('vm-n').value||4,secs=+$('vm-s').value||4;st('writing the script...');
   const r=await fetch('/api/video/plan',{method:'POST',headers:hd(),body:JSON.stringify({prompt:prompt,n:n})}),d=await r.json();
   if(!d.ok)throw new Error(d.error||'could not plan');
   const S=d.scenes,pal=[['#0f2027','#2c5364'],['#41295a','#2f0743'],['#134e5e','#71b280'],['#614385','#516395'],['#232526','#414345'],['#42275a','#734b6d']];let miss=0;
   for(let i=0;i<S.length;i++){if(abort)break;st('making picture '+(i+1)+' of '+S.length+'... (keep this screen open)');S[i].img=await pic(S[i].p,Math.floor(Math.random()*9e5));S[i].dir=i%2?-1:1;S[i].g=pal[i%pal.length];if(!S[i].img){miss++;if(!S[i].c)S[i].c=S[i].p.slice(0,60)}await sleep(800)}
   if(abort)throw new Error('stopped');
   const mt=mime(),stream=cv.captureStream(FPS),rec=new MediaRecorder(stream,mt?{mimeType:mt,videoBitsPerSecond:3000000}:{}),chunks=[];
   rec.ondataavailable=e=>{if(e.data&&e.data.size)chunks.push(e.data)};
   const done=new Promise(res=>{rec.onstop=res});rec.start(300);
   const total=S.length*secs;cx.fillStyle='#000';cx.fillRect(0,0,W,H);
   await new Promise(res=>{const t0=performance.now();(function frame(now){if(abort){res();return}const e=(now-t0)/1000;if(e>=total+.4){res();return}
     const i=Math.min(S.length-1,Math.floor(e/secs)),loc=Math.min(1,(e-i*secs)/secs),into=e-i*secs;cx.fillStyle='#000';cx.fillRect(0,0,W,H);
     if(i>0&&into<XF)scene(S[i-1],1,1);scene(S[i],loc,i>0&&into<XF?into/XF:1);
     st('recording '+Math.min(100,Math.round(e/total*100))+'%'+(miss?' ('+miss+' picture(s) used a plain card)':''));requestAnimationFrame(frame)})(t0)});
   await sleep(350);rec.stop();await done;
   if(abort)throw new Error('stopped');
   const type=(rec.mimeType||mt||'video/webm').split(';')[0],blob=new Blob(chunks,{type:type});
   if(blob.size<2000)throw new Error('the recording came out empty');
   if(outUrl)URL.revokeObjectURL(outUrl);outUrl=URL.createObjectURL(blob);
   const v=$('vm-out');v.src=outUrl;v.style.display='';const a=$('vm-dl');a.href=outUrl;a.download='xerox-video-'+Date.now()+'.'+(type.indexOf('mp4')>=0?'mp4':'webm');a.style.display='';
   st('done: "'+(d.title||'video')+'" ('+Math.round(blob.size/1024)+' KB). Tap save() to keep it.');try{v.play()}catch(e){}
  }catch(e){st('Video failed: '+(e&&e.message||e))}
  finally{busy=false;try{if(wl)wl.release()}catch(e){}wl=null;$('vm-go').style.display='';$('vm-x').style.display='none'}}
 $('vm-go').onclick=()=>make($('vm-p').value);$('vm-x').onclick=()=>{abort=true;st('stopping...')};
 $('vm-p').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();make($('vm-p').value)}});
 window.vmStart=function(p){if(busy)return 'A video is already being made. Wait for it to finish, or tap stop() in video.py.';openApp('video');$('vm-p').value=p;setTimeout(()=>make(p),400);return 'Making your video in video.py: I write the script, make the pictures, then record it. Keep this screen open, it takes about a minute or two.'};
})();
try{xboot('3')}catch(e){}
</script></body></html>
"""


# ======================= SEARCH ENGINE (search.py app) =======================
HEADERS = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}


def clean_link(href):
    if "uddg=" in href:
        qs = parse_qs(urlparse(href).query)
        return unquote(qs.get("uddg", [href])[0])
    return href


def web_search(query, max_results=10):
    try:
        r = requests.post("https://html.duckduckgo.com/html/", data={"q": query}, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(r.text, "html.parser")
        results = []
        for item in soup.select("div.result"):
            link = item.select_one("a.result__a")
            snippet = item.select_one(".result__snippet")
            if not link:
                continue
            results.append({
                "title": link.get_text(" ", strip=True),
                "href": clean_link(link.get("href", "")),
                "body": snippet.get_text(" ", strip=True) if snippet else "",
            })
            if len(results) >= max_results:
                break
        return results
    except Exception as e:
        print("Web search error:", e)
        return []


def image_search(query, max_results=20):
    if not PIXABAY_KEY:
        return None
    try:
        r = requests.get("https://pixabay.com/api/", params={"key": PIXABAY_KEY, "q": query, "per_page": max_results,
                         "image_type": "photo", "safesearch": "true"}, timeout=15)
        return [{"thumb": h["webformatURL"], "page": h["pageURL"], "title": h.get("tags", "")}
                for h in r.json().get("hits", [])]
    except Exception as e:
        print("Image search error:", e)
        return []


def video_search(query, max_results=10):
    if not YOUTUBE_KEY:
        return None
    try:
        r = requests.get("https://www.googleapis.com/youtube/v3/search", params={"key": YOUTUBE_KEY, "q": query,
                         "part": "snippet", "type": "video", "maxResults": max_results, "safeSearch": "moderate"}, timeout=15)
        out = []
        for it in r.json().get("items", []):
            sn = it["snippet"]
            out.append({"title": sn["title"], "channel": sn["channelTitle"], "thumb": sn["thumbnails"]["medium"]["url"],
                        "url": "https://www.youtube.com/watch?v=" + it["id"]["videoId"]})
        return out
    except Exception as e:
        print("Video search error:", e)
        return []


def missing_key_msg(name, url):
    return (f"<p>{name} search needs a free API key. Get one at "
            f"<a href='{url}' target='_blank'>{url}</a> and paste it at the top of xerox.py.</p>")


def render_results(q, kind):
    html = ""
    if kind == "all":
        results = web_search(q)
        if not results:
            html += "<p>No results found (or search is busy, try again).</p>"
        for r in results:
            html += f"""
  <div class="r">
    <a href="{escape(r['href'])}" target="_blank"><b>{escape(r['title'])}</b></a><br>
    <small>{escape(r['href'])}</small><br>
    <span>{escape(r['body'])}</span>
  </div>"""
    elif kind == "images":
        results = image_search(q)
        if results is None:
            html += missing_key_msg("Image", "https://pixabay.com/api/docs/")
        elif not results:
            html += "<p>No images found.</p>"
        else:
            html += '<div class="grid">'
            for r in results:
                html += (f'<a href="{escape(r["page"])}" target="_blank">'
                         f'<img src="{escape(r["thumb"])}" alt="{escape(r["title"])}" loading="lazy"></a>')
            html += "</div>"
    else:
        results = video_search(q)
        if results is None:
            html += missing_key_msg("Video", "https://console.cloud.google.com/")
        elif not results:
            html += "<p>No videos found.</p>"
        for r in results or []:
            html += f"""
  <a class="v" href="{escape(r['url'])}" target="_blank">
    <img src="{escape(r['thumb'])}" alt="">
    <div><b>{escape(r['title'])}</b><span>{escape(r['channel'])}</span></div>
  </a>"""
    return html


@app.route("/api/search")
def api_search():
    q = request.args.get("q", "").strip()
    kind = request.args.get("type", "all")
    if kind not in ("all", "images", "videos"):
        kind = "all"
    if not q:
        return Response("", mimetype="text/html")
    return Response(render_results(q, kind), mimetype="text/html")


# ======================= GPS NAVIGATION (gps.py app) =======================
GPS_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>XEROX GPS</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<style>
:root{--bg:#fff;--ink:#10231c;--line:#c8d6cf;--go:#00734d}
@media (prefers-color-scheme:dark){:root{--bg:#13201b;--ink:#eef6f2;--line:#355046;--go:#168a62}}
*{box-sizing:border-box}
html,body{height:100%;margin:0}
body{display:flex;flex-direction:column;background:var(--bg);color:var(--ink);font:16px system-ui,sans-serif}
header{padding:8px;display:flex;gap:6px}
input{flex:1;min-width:0;padding:12px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink);font:inherit}
button{padding:12px 14px;border:0;border-radius:8px;background:var(--go);color:#fff;font:inherit}
#results button{display:block;width:100%;text-align:left;background:var(--bg);color:var(--ink);border:1px solid var(--go);border-radius:8px;margin:4px 0}
#results{max-height:35%;overflow:auto}
#map{flex:1}
footer{padding:10px}
#next{font-size:1.25rem;font-weight:600}
.row{display:flex;gap:6px;margin-top:8px}
</style>
</head>
<body>
<header>
  <input id="q" placeholder="Where are you going?">
  <button id="search">Search</button>
</header>
<div id="results"></div>
<div id="map"></div>
<footer>
  <div id="next">Finding your location…</div>
  <div id="info">You can also tap the map to choose a destination.</div>
  <div class="row"><button id="center">Follow me</button><button id="stop">Stop route</button><button id="sat">Satellite</button></div>
</footer>
<script>
const $ = id => document.getElementById(id);
const map = L.map('map').setView([-13.96, 33.79], 12);
const streets = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  {maxZoom: 19, attribution: '© OpenStreetMap'});
const sat = L.layerGroup([
  L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    {maxZoom: 19, maxNativeZoom: 17, attribution: 'Imagery © Esri, Maxar, Earthstar Geographics'}),
  L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
    {maxZoom: 19, maxNativeZoom: 17})
]);
let satOn = false;
try { satOn = localStorage.getItem('gps_sat') === '1'; } catch (e) {}

let me = null, meDot, ring, dest = null, destPin, line, steps = [], i = 1;
let follow = true, said = -1, lastRoute = 0, routeId = 0;

function speak(t){
  if (!window.speechSynthesis) return;
  speechSynthesis.cancel();
  speechSynthesis.speak(new SpeechSynthesisUtterance(t));
}
const far = m => m < 1000 ? Math.round(m) + ' m' : (m / 1000).toFixed(1) + ' km';

function words(s){
  const m = s.maneuver, road = s.name ? ' onto ' + s.name : '';
  if (m.type === 'arrive') return 'Arrive at your destination';
  if (m.type.includes('roundabout') || m.type === 'rotary')
    return 'At the roundabout, take exit ' + (m.exit || 1) + road;
  if (m.modifier === 'uturn') return 'Make a U-turn' + road;
  if (m.modifier === 'straight') return 'Continue straight' + road;
  return 'Turn ' + (m.modifier || 'ahead') + road;
}

/* distance in metres from my position to the nearest part of the route */
function offRoute(){
  const k = Math.cos(me.lat * Math.PI / 180) * 111320;
  const xy = p => L.point((p.lng - me.lng) * k, (p.lat - me.lat) * 111320);
  const pts = line.getLatLngs().map(xy), o = L.point(0, 0);
  let best = Infinity;
  for (let n = 1; n < pts.length; n++)
    best = Math.min(best, L.LineUtil.pointToSegmentDistance(o, pts[n-1], pts[n]));
  return best;
}

async function route(){
  if (!me || !dest) return;
  const id = ++routeId;
  lastRoute = Date.now();
  $('info').textContent = 'Finding the road…';
  try {
    const url = 'https://router.project-osrm.org/route/v1/driving/' +
      me.lng + ',' + me.lat + ';' + dest.lng + ',' + dest.lat +
      '?overview=full&geometries=geojson&steps=true';
    const data = await (await fetch(url)).json();
    if (id !== routeId) return;
    if (data.code !== 'Ok') throw new Error(data.code);
    const r = data.routes[0];
    if (line) line.remove();
    line = L.polyline(r.geometry.coordinates.map(c => [c[1], c[0]]),
      {color: satOn ? '#ffd400' : '#0a66ff', weight: 6}).addTo(map);
    steps = r.legs[0].steps; i = 1; said = -1;
    $('info').textContent = far(r.distance) + ', about ' +
      Math.round(r.duration / 60) + ' min by car';
    guide();
  } catch (e) {
    if (id === routeId)
      $('info').textContent = 'No route found. Check your internet and try again.';
  }
}

function guide(){
  if (!line || !steps[i]) return;
  const left = me.distanceTo(dest);
  if (left < 30){ speak('You have arrived'); stop(); $('next').textContent = 'You have arrived'; return; }
  const at = s => L.latLng(s.maneuver.location[1], s.maneuver.location[0]);
  let d = me.distanceTo(at(steps[i]));
  if (d < 25 && steps[i+1]){ i++; d = me.distanceTo(at(steps[i])); }
  const text = words(steps[i]);
  $('next').textContent = 'In ' + far(d) + ': ' + text;
  if (d < 150 && said !== i){ said = i; speak('In ' + Math.round(d) + ' metres, ' + text); }
  if (offRoute() > 60 && Date.now() - lastRoute > 20000){ speak('Finding a new route'); route(); }
}

function setDest(latlng){
  dest = L.latLng(latlng);
  if (destPin) destPin.remove();
  destPin = L.marker(dest).addTo(map);
  $('results').replaceChildren();
  follow = true;
  $('next').textContent = 'Finding the road…';
  if (me) route(); else $('info').textContent = 'Waiting for your location…';
}

function stop(){
  routeId++;
  if (line) line.remove();
  if (destPin) destPin.remove();
  line = destPin = dest = null; steps = [];
  $('next').textContent = 'No route';
  $('info').textContent = 'Search or tap the map to choose a destination.';
}

async function search(){
  const q = $('q').value.trim();
  if (!q) return;
  $('results').textContent = 'Searching…';
  try {
    const res = await fetch('https://nominatim.openstreetmap.org/search?format=json&limit=5&countrycodes=mw&q=' + encodeURIComponent(q));
    const list = await res.json();
    $('results').replaceChildren();
    if (!list.length) $('results').textContent = 'Not found. Tap the place on the map instead.';
    const choose = p => { const at = [+p.lat, +p.lon]; map.setView(at, 15); setDest(at); };
    if (list.length === 1) { choose(list[0]); return; }
    if (list.length) $('next').textContent = 'Tap a place below to start';
    list.forEach(p => {
      const b = document.createElement('button');
      b.textContent = '\u27a4 ' + p.display_name;
      b.onclick = () => choose(p);
      $('results').append(b);
    });
  } catch (e) { $('results').textContent = 'Search failed. Check your internet.'; }
}

$('search').onclick = search;
$('q').onkeydown = e => { if (e.key === 'Enter') search(); };
$('stop').onclick = stop;
function setSat(on) {
  satOn = on;
  if (on) { map.removeLayer(streets); sat.addTo(map); } else { map.removeLayer(sat); streets.addTo(map); }
  $('sat').textContent = on ? 'Street map' : 'Satellite';
  if (line) line.setStyle({color: on ? '#ffd400' : '#0a66ff'});
  try { localStorage.setItem('gps_sat', on ? '1' : '0'); } catch (e) {}
}
$('sat').onclick = () => setSat(!satOn);
setSat(satOn);
$('center').onclick = () => { follow = true; if (me) map.setView(me, 17); };
map.on('click', e => setDest(e.latlng));
map.on('dragstart', () => follow = false);

if (!navigator.geolocation) $('next').textContent = 'This browser has no GPS. Open in Chrome.';
else navigator.geolocation.watchPosition(pos => {
  const first = !me;
  me = L.latLng(pos.coords.latitude, pos.coords.longitude);
  if (!meDot){
    ring = L.circle(me, {radius: pos.coords.accuracy, weight: 1}).addTo(map);
    meDot = L.circleMarker(me, {radius: 8, color: '#fff', fillColor: '#0a66ff', fillOpacity: 1}).addTo(map);
  }
  meDot.setLatLng(me); ring.setLatLng(me).setRadius(pos.coords.accuracy);
  if (first){ map.setView(me, 16); $('next').textContent = 'Location found'; }
  else if (follow && line) map.panTo(me);
  if (dest && !line && Date.now() - lastRoute > 10000) route(); else guide();
}, err => {
  $('next').textContent = err.code === 1
    ? 'Location is blocked. Allow it for this site in Chrome settings.'
    : 'No GPS signal yet. Turn on Location and go outside.';
}, {enableHighAccuracy: true, maximumAge: 2000, timeout: 20000});

/* keep the screen on while navigating, where the browser allows it */
const awake = () => navigator.wakeLock && navigator.wakeLock.request('screen').catch(() => {});
awake();
document.addEventListener('visibilitychange', () => { if (!document.hidden) awake(); });
</script>
</body>
</html>"""


@app.route("/gps")
def gps_page():
    return Response(GPS_PAGE, mimetype="text/html")


@app.route("/search")
def search_page():
    return Response(SEARCH_PAGE, mimetype="text/html")


SEARCH_PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Search</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&display=swap">
<style>
:root{--bg:#fff;--fg:#202124;--muted:#5f6368;--line:#dadce0;--link:#1a0dab;--url:#006621;--accent:#1a73e8;--card:#f1f3f4}
[data-theme="dark"]{--bg:#202124;--fg:#e8eaed;--muted:#9aa0a6;--line:#3c4043;--link:#8ab4f8;--url:#81c995;--accent:#8ab4f8;--card:#303134}
*{box-sizing:border-box}html{font-size:100%}
body{font-family:'JetBrains Mono',ui-monospace,Menlo,Consolas,monospace;margin:0;background:var(--bg);color:var(--fg)}
button{font:inherit;color:inherit;cursor:pointer}*{font-family:'JetBrains Mono',ui-monospace,Menlo,Consolas,monospace!important}
.bar{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:.5rem;padding:.5rem .75rem;background:var(--bg);border-bottom:1px solid var(--line)}
.ib{min-width:2.4rem;height:2.4rem;border-radius:.6rem;border:1px solid var(--line);background:var(--card);font-size:1.2rem;line-height:1;display:flex;align-items:center;justify-content:center}
.count{font-size:.95rem;font-weight:bold}.brand{font-weight:bold;margin-left:.25rem;font-size:1.05rem}
.wrap{padding:.75rem}form{display:flex;gap:.5rem}
input[name=q]{flex:1;min-width:0;padding:.6rem;font-size:1rem;border-radius:.5rem;border:1px solid var(--line);background:var(--card);color:var(--fg)}
.go{padding:.6rem .9rem;border-radius:.5rem;border:1px solid var(--line);background:var(--card)}
.tabs{margin:.75rem 0;border-bottom:1px solid var(--line)}
.tab{display:inline-block;padding:.5rem .9rem;border:0;background:none;color:var(--muted);border-bottom:3px solid transparent;font-size:1rem}
.tab.active{color:var(--accent);border-bottom-color:var(--accent);font-weight:bold}
.hint{color:var(--muted)}#results a{color:var(--link)}
.r{margin:1rem 0}.r small{color:var(--url);word-break:break-all}
.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:.5rem}
.grid img{width:100%;height:9rem;object-fit:cover;border-radius:.5rem}
.v{display:flex;gap:.7rem;margin:.9rem 0;text-decoration:none;color:var(--fg)!important}
.v img{width:9rem;border-radius:.5rem}.v b{display:block}.v span{color:var(--muted);font-size:.85rem}
#backdrop{display:none;position:fixed;inset:0;z-index:8}
#menu{display:none;position:fixed;top:3.4rem;left:.6rem;z-index:9;min-width:15rem;background:var(--bg);border:1px solid var(--line);border-radius:.7rem;box-shadow:0 6px 20px rgba(0,0,0,.3);padding:.3rem 0}
#menu button{display:flex;justify-content:space-between;align-items:center;width:100%;padding:.75rem 1rem;border:0;background:none;text-align:left;font-size:1rem}
#menu button:active{background:var(--card)}
.zrow{display:flex;justify-content:space-between;align-items:center;padding:.5rem 1rem}
.zrow .zb{display:flex;align-items:center;gap:.5rem}
.zrow .zb button{width:2.2rem;height:2.2rem;padding:0;justify-content:center;border:1px solid var(--line);border-radius:.5rem;background:var(--card)}
.panel{display:none;position:fixed;inset:0;z-index:20;background:var(--bg);overflow-y:auto}
.phead{position:sticky;top:0;display:flex;align-items:center;gap:.5rem;padding:.6rem .75rem;background:var(--bg);border-bottom:1px solid var(--line)}
.phead h3{margin:0;flex:1;font-size:1.1rem}
.pbtn{padding:.5rem .8rem;border-radius:.5rem;border:1px solid var(--line);background:var(--card)}
.pbody{padding:.75rem}
#tabsGrid{display:grid;grid-template-columns:repeat(2,1fr);gap:.7rem}
.tcard{position:relative;padding:.8rem;padding-right:2.2rem;min-height:5rem;border-radius:.7rem;background:var(--card);border:2px solid var(--line)}
.tcard.cur{border-color:var(--accent)}.ttitle{font-weight:bold;word-break:break-word}
.tsub{color:var(--muted);font-size:.85rem;margin-top:.3rem}
.tx{position:absolute;top:.3rem;right:.3rem;width:1.9rem;height:1.9rem;border-radius:50%;border:0;background:none;font-size:1rem}
.hitem{padding:.8rem .25rem;border-bottom:1px solid var(--line)}
.hitem b{display:block;word-break:break-word}.hitem span{color:var(--muted);font-size:.8rem}
</style></head><body>
<div class="bar">
 <button class="ib" id="btnMenu" aria-label="Menu">&#8942;</button>
 <button class="ib count" id="btnTabs" aria-label="Tabs"><span id="count">1</span></button>
 <button class="ib" id="btnNew" aria-label="New tab">+</button>
 <span class="brand">Search</span>
</div>
<div id="backdrop"></div>
<div id="menu">
 <button id="mNew">New tab</button>
 <button id="mHist">History</button>
 <button id="mTheme"><span>Dark theme</span><span id="themeState">Off</span></button>
 <div class="zrow"><span>Zoom</span><div class="zb"><button id="zOut">&minus;</button><span id="zVal">100%</span><button id="zIn">+</button></div></div>
</div>
<div class="wrap">
 <form id="form"><input name="q" id="q" placeholder="Search anything..." autocomplete="off"><button class="go">Search</button></form>
 <div class="tabs">
  <button class="tab" data-type="all">All</button>
  <button class="tab" data-type="images">Images</button>
  <button class="tab" data-type="videos">Videos</button>
 </div>
 <div id="results"></div>
</div>
<div class="panel" id="tabsPanel">
 <div class="phead"><h3>Tabs</h3><button class="pbtn" id="tpNew">+ New tab</button><button class="pbtn" data-close="1">Done</button></div>
 <div class="pbody"><div id="tabsGrid"></div></div>
</div>
<div class="panel" id="histPanel">
 <div class="phead"><h3>History</h3><button class="pbtn" id="hClear">Clear</button><button class="pbtn" data-close="1">Close</button></div>
 <div class="pbody" id="histList"></div>
</div>
<script>
const $=id=>document.getElementById(id);
const LABEL={all:'Web',images:'Images',videos:'Videos'};
let tabs=[],active=null,hist=[],zoom=100;
function rid(){return Date.now().toString(36)+Math.random().toString(36).slice(2,6)}
function jget(k,d){try{const v=localStorage.getItem(k);return v?JSON.parse(v):d}catch(e){return d}}
function jset(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
function save(){jset('tabs_v1',{tabs:tabs,active:active})}
function cur(){return tabs.find(t=>t.id===active)}
function blankTab(){return{id:rid(),q:'',type:'all',html:''}}
function render(){
 const t=cur();$('q').value=t.q||'';
 document.querySelectorAll('.tab').forEach(b=>b.classList.toggle('active',b.dataset.type===t.type));
 $('results').innerHTML=t.html||'<p class="hint">Type something to search.</p>';
 $('count').textContent=tabs.length;
}
async function search(q,type){
 q=(q||'').trim();const t=cur();t.type=type||t.type;
 if(!q){render();save();return}
 const id=t.id,ty=t.type;t.q=q;t.html='<p class="hint">Searching...</p>';render();
 try{const r=await fetch('/api/search?q='+encodeURIComponent(q)+'&type='+ty);t.html=await r.text()}
 catch(e){t.html='<p class="hint">Could not search. Check your connection.</p>'}
 addHist(q,ty);save();if(active===id)render();
}
function newTab(){const t=blankTab();tabs.push(t);active=t.id;save();closeAll();render();$('q').focus()}
function closeTab(id){
 const i=tabs.findIndex(t=>t.id===id);if(i<0)return;tabs.splice(i,1);
 if(!tabs.length)tabs.push(blankTab());
 if(!tabs.find(t=>t.id===active))active=tabs[Math.max(0,i-1)].id;
 save();render();buildTabs();
}
function buildTabs(){
 const g=$('tabsGrid');g.innerHTML='';
 tabs.forEach(t=>{
  const c=document.createElement('div');c.className='tcard'+(t.id===active?' cur':'');
  const title=document.createElement('div');title.className='ttitle';title.textContent=t.q||'New tab';
  const sub=document.createElement('div');sub.className='tsub';sub.textContent=t.q?LABEL[t.type]:'Empty';
  const x=document.createElement('button');x.className='tx';x.textContent='\u2715';
  x.onclick=e=>{e.stopPropagation();closeTab(t.id)};
  c.onclick=()=>{active=t.id;save();closeAll();render()};
  c.append(title,sub,x);g.appendChild(c);
 });
}
function addHist(q,type){
 if(hist.length&&hist[0].q===q&&hist[0].type===type)return;
 hist.unshift({q:q,type:type,time:Date.now()});hist=hist.slice(0,100);jset('hist_v1',hist);
}
function buildHist(){
 const box=$('histList');box.innerHTML='';
 if(!hist.length){const p=document.createElement('p');p.className='hint';p.textContent='No history yet.';box.appendChild(p);return}
 hist.forEach(h=>{
  const d=document.createElement('div');d.className='hitem';
  const b=document.createElement('b');b.textContent=h.q;
  const s=document.createElement('span');s.textContent=LABEL[h.type]+' \u00b7 '+new Date(h.time).toLocaleString();
  d.append(b,s);d.onclick=()=>{closeAll();search(h.q,h.type)};box.appendChild(d);
 });
}
function openMenu(){$('menu').style.display='block';$('backdrop').style.display='block'}
function closeMenu(){$('menu').style.display='none';$('backdrop').style.display='none'}
function closePanels(){$('tabsPanel').style.display='none';$('histPanel').style.display='none'}
function closeAll(){closeMenu();closePanels()}
function applyTheme(dark){document.documentElement.setAttribute('data-theme',dark?'dark':'light');$('themeState').textContent=dark?'On':'Off'}
function applyZoom(){document.documentElement.style.fontSize=zoom+'%';$('zVal').textContent=zoom+'%'}
$('btnMenu').onclick=openMenu;$('backdrop').onclick=closeMenu;$('btnNew').onclick=newTab;
$('btnTabs').onclick=()=>{buildTabs();$('tabsPanel').style.display='block'};
$('tpNew').onclick=newTab;$('mNew').onclick=newTab;
$('mHist').onclick=()=>{closeMenu();buildHist();$('histPanel').style.display='block'};
$('hClear').onclick=()=>{hist=[];jset('hist_v1',hist);buildHist()};
document.querySelectorAll('[data-close]').forEach(b=>b.onclick=closePanels);
$('mTheme').onclick=()=>{const dark=document.documentElement.getAttribute('data-theme')!=='dark';applyTheme(dark);jset('dark_v1',dark)};
$('zIn').onclick=()=>{zoom=Math.min(200,zoom+10);applyZoom();jset('zoom_v1',zoom)};
$('zOut').onclick=()=>{zoom=Math.max(70,zoom-10);applyZoom();jset('zoom_v1',zoom)};
$('form').onsubmit=e=>{e.preventDefault();search($('q').value,cur().type)};
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>{
 const t=cur();const q=$('q').value.trim()||t.q;
 if(q)search(q,b.dataset.type);else{t.type=b.dataset.type;render();save()}
});
(function init(){
 const s=jget('tabs_v1',null);
 if(s&&s.tabs&&s.tabs.length){tabs=s.tabs;active=s.active}
 if(!tabs.length){tabs=[blankTab()]}
 if(!cur())active=tabs[0].id;
 hist=jget('hist_v1',[]);
 let dark=jget('dark_v1',null);
 if(dark===null)dark=window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches;
 applyTheme(dark);zoom=jget('zoom_v1',100);applyZoom();render();
})();
</script></body></html>"""


# ======================= XEROX AI (chat.py app) =======================
# A tiny assistant written from scratch: it understands a few commands, does
# maths, and learns from you (teach: question => answer). No internet needed.
try:
    BRAIN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xerox_brain.json")
except NameError:
    BRAIN_FILE = "xerox_brain.json"

STOP = set("a an the is are was were be to of in on at for and or do does did you your i me my it this that what who how can".split())

_BY = "I'm XEROX AI, coded by " + CREATOR + ". He built XEROX, the phone system I live in, in Python, HTML, CSS and JS. My thinking runs on an underlying AI model that he connected to it."
SEED = {
    "who are you": "I am XEROX AI, a tiny assistant written in Python that lives inside your XEROX phone system. " + _BY,
    "who am i": "You are " + CREATOR + ", the one who coded me.",
    "what can you do": "I do maths, tell the time and date, and learn new answers from you. Type help to see everything.",
    "how do you work": "I split your words into keywords and find the closest answer you taught me. No internet needed.",
}
for _q in ("who made you", "who created you", "who coded you", "who built you", "who programmed you",
           "who is your creator", "who is your owner"):
    SEED[_q] = _BY

# ======================= MEMORY (about you + remembered conversations) =======================
# Three files are created next to xerox.py:
#   xerox_about_me.txt  - what the AI knows about you. Edit it any time (no restart needed).
#   xerox_chatlog.json  - every conversation, saved so the AI remembers after a restart.
#   xerox_facts.json    - things you told it with:  remember: ...
# NOTE: the about-me text and recent chat history are sent to the AI provider with each AI message.
ABOUT_FILE = os.path.join(_kd, "xerox_about_me.txt")
CHATLOG_FILE = os.path.join(_kd, "xerox_chatlog.json")
FACTS_FILE = os.path.join(_kd, "xerox_facts.json")

DEFAULT_ABOUT = """The user is Matthew Ponyani, 18 years old, who lives in a town. He coded XEROX and XEROX AI himself in Python on an Android phone (Pydroid 3).
Education: MSCE certificate level.
Skills: HTML, CSS, Python.
Contact: email ponyanimatthew5@gmail.com, portfolio ponyanimatthew.github.io. Instagram and Facebook: MATTHEW PONYANI.
Business: Matthew Electronics, selling Samsung LCDs, original chargers, screen protectors, silicon cases and ear pods.
Projects he is building or has built: XEROX (his own phone system in HTML/CSS/JS plus Python, with notes, calculator, search engine, chat AI, music, video, alarm and a hologram screen); a Python/Flask web search engine; a Flask quotes website (love, lifestyle, courage, memes) with login and Google sign-in; an Expense Tracker web app; XEROX P LIBRARY, a book-finder site for students; a Personal Brand Hub website (bio, resume, articles, contact form); a product catalog site for Matthew Electronics; an idea for an online MSCE exam-prep platform and an MSCE Mathematics revision pack.
Goals: build his own AI, and start earning online (freelancing and digital products) using only his phone.
How he likes things: he wants to write the code himself and understand it, uses a phone for everything, and likes short, clear, step-by-step help.
Add or change lines in this file any time; XEROX AI reads it on every message."""


# ======================= PHONE TOOLS (storage, temperature, settings, images) =======================
SYSFS = "/sys"
SETTINGS_MAP = {
    "settings": "android.settings.SETTINGS", "wifi": "android.settings.WIFI_SETTINGS", "wi-fi": "android.settings.WIFI_SETTINGS",
    "bluetooth": "android.settings.BLUETOOTH_SETTINGS", "battery": "android.settings.BATTERY_SAVER_SETTINGS",
    "display": "android.settings.DISPLAY_SETTINGS", "sound": "android.settings.SOUND_SETTINGS",
    "location": "android.settings.LOCATION_SOURCE_SETTINGS", "storage": "android.settings.INTERNAL_STORAGE_SETTINGS",
    "apps": "android.settings.APPLICATION_SETTINGS", "accessibility": "android.settings.ACCESSIBILITY_SETTINGS",
    "security": "android.settings.SECURITY_SETTINGS", "date": "android.settings.DATE_SETTINGS",
    "language": "android.settings.LOCALE_SETTINGS", "network": "android.settings.WIRELESS_SETTINGS",
    "airplane": "android.settings.AIRPLANE_MODE_SETTINGS", "developer": "android.settings.APPLICATION_DEVELOPMENT_SETTINGS",
    "nfc": "android.settings.NFC_SETTINGS", "data usage": "android.settings.DATA_USAGE_SETTINGS",
}
SETTINGS_RE = re.compile(r"^(?:please\s+)?(?:open|show|go to|take me to|launch)\s+(?:the\s+|my\s+|phone\s+)*("
                         + "|".join(sorted((re.escape(k) for k in SETTINGS_MAP), key=len, reverse=True)) + r")(?:\s+settings)?$")


def _read(path):
    with open(path) as f:
        return f.read().strip()


def phone_storage():
    gb = lambda b: round(b / 1024 ** 3, 1)
    for p in ("/storage/emulated/0", "/sdcard", os.path.expanduser("~"), "."):
        try:
            u = shutil.disk_usage(p)
            return "Storage: %s GB free of %s GB (%d%% used)." % (gb(u.free), gb(u.total), round(u.used * 100 / u.total))
        except Exception:
            continue
    return "I could not read the storage on this phone."


def phone_ram():
    try:
        info = {}
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            info[k] = int(v.split()[0])
        return "RAM: %.1f GB free of %.1f GB." % (info.get("MemAvailable", info.get("MemFree", 0)) / 1048576, info["MemTotal"] / 1048576)
    except Exception:
        return ""


def phone_battery():
    base = os.path.join(SYSFS, "class/power_supply/battery")
    try:
        return "Battery: %s%%, %s." % (_read(os.path.join(base, "capacity")), _read(os.path.join(base, "status")).lower())
    except Exception:
        return ""


def phone_temp():
    for rel in ("class/power_supply/battery/temp", "class/power_supply/battery/batt_temp", "class/power_supply/bms/temp"):
        try:
            v = int(_read(os.path.join(SYSFS, rel)))
            c = v / 10.0 if abs(v) > 100 else float(v)
            note = "hot, let the phone rest and take off its case" if c >= 45 else "warm" if c >= 40 else "normal"
            return "Battery temperature: %.1f °C (%s)." % (c, note)
        except Exception:
            continue
    try:
        for z in sorted(glob.glob(os.path.join(SYSFS, "class/thermal/thermal_zone*"))):
            try:
                kind = _read(z + "/type").lower()
                v = int(_read(z + "/temp"))
            except Exception:
                continue
            if "batt" in kind or "cpu" in kind or "soc" in kind:
                return "%s temperature: %.1f °C." % (kind, v / 1000.0 if abs(v) > 1000 else float(v))
    except Exception:
        pass
    return ("Android is hiding the temperature from apps on this phone, so I cannot read it. "
            "Samsung phones show it in Settings > Battery > Battery information, or dial *#0228# on some models.")


def phone_report():
    return "\n".join(x for x in (phone_battery(), phone_temp(), phone_storage(), phone_ram()) if x)


def open_settings(key):
    action = SETTINGS_MAP[key]
    key = "the Settings app" if key == "settings" else key + " settings"
    ran = False
    for exe in ("am", "/system/bin/am"):
        try:
            r = subprocess.run([exe, "start", "-a", action, "-f", "268435456"], capture_output=True, text=True, timeout=8)
            out = (r.stdout + r.stderr).lower()
            if r.returncode == 0 and "error" not in out and "exception" not in out and "denied" not in out:
                ran = True
                break
        except Exception:
            continue
    if not ran:
        return "I could not ask Android to open " + key + " from Pydroid. Open it yourself from the Settings app."
    return ("I asked Android to open " + key + ". If your screen did not change, Android blocked it: go to Settings > Apps > "
            "Pydroid 3 > Display over other apps (Appear on top), turn it on, and ask again. I can open these screens but I cannot change settings for you.")


_IMG_A = re.compile(r"^(?:please\s+)?(?:create|generate|make|draw|paint|design|imagine|show me)\s+(?:me\s+)?(?:an?\s+|the\s+|some\s+)?"
                    r"(?:image|picture|photo|drawing|painting|illustration|logo|wallpaper|poster|artwork)\s*(?:of|showing|with|for|about|:)?\s*(.+)$", re.I)
_IMG_B = re.compile(r"^(?:please\s+)?(?:draw|paint)\s+(?:me\s+)?(.+)$", re.I)


def image_request(msg):
    m = _IMG_A.match(msg.strip()) or _IMG_B.match(msg.strip())
    p = m.group(1).strip(" .!?")[:300] if m else ""
    if re.match(r"^(an?\s+|the\s+)?(conclusion|line under|line between|blank|breath|bath|salary|comparison|parallel|distinction|inference)", p, re.I):
        return None
    return p or None


def image_url(prompt):
    import random
    from urllib.parse import quote
    prompt = prompt.rstrip(" .,") + ", highly detailed, sharp focus, high resolution, professional photo quality"
    return IMAGE_URL.replace("{prompt}", quote(prompt)).replace("{seed}", str(random.randint(1, 999999)))


# ======================= AI VIDEO MAKER (video.py) =======================
# The AI writes a short scene script, makes one picture per scene (free image service), and the PHONE turns them into a real video
# (slow zoom, crossfades, captions) and records it. No video API key needed. Typing  video: your idea  in holo.py starts it too.
VIDEO_STYLE = ", cinematic, vertical composition, highly detailed, dramatic lighting, no text, no letters, no watermark"
VIDEO_VARIETY = ["wide establishing shot", "close-up detail", "dramatic angle", "moving action", "golden hour light", "final wide shot"]


def plan_video(prompt, n):
    prompt = re.sub(r"\s+", " ", str(prompt or "")).strip()[:400]
    system = ("You are a film director. Turn the idea into exactly %d short scenes for a vertical video. Reply with ONLY JSON, no markdown: "
              '{"title": "short title", "scenes": [{"caption": "max 10 words shown on screen", "image": "one vivid sentence describing the picture: subject, place, light, mood. Never ask for text or letters in the picture"}]}' % n)
    txt, err = call_llm(system, [{"role": "user", "content": "Idea: " + prompt + "\nScenes: %d" % n}], 1500, 70, pro=True)
    scenes, title = [], prompt[:40]
    try:
        m = re.search(r"\{.*\}", txt or "", re.S)
        d = json.loads(m.group(0)) if m else {}
        title = str(d.get("title") or title)[:60]
        for sc in (d.get("scenes") or [])[:n]:
            if isinstance(sc, dict) and str(sc.get("image") or "").strip():
                scenes.append({"c": re.sub(r"\s+", " ", str(sc.get("caption") or ""))[:90], "p": re.sub(r"\s+", " ", str(sc["image"]))[:300]})
    except Exception:
        scenes = []
    if len(scenes) < 2:  # the AI was busy or sent junk: still make a video from the idea itself
        scenes = [{"c": (prompt if i == 0 else ""), "p": prompt + ", " + VIDEO_VARIETY[i % len(VIDEO_VARIETY)]} for i in range(n)]
    return {"ok": True, "title": title, "scenes": scenes}


@app.route("/api/video/plan", methods=["POST"])
def api_video_plan():
    d = request.get_json(silent=True)
    if not isinstance(d, dict) or not token_ok():
        return jres({"ok": False, "error": "Reload the XEROX page and try again."}, 403)
    p = str(d.get("prompt") or "").strip()
    if not p:
        return jres({"ok": False, "error": "Describe your video first."}, 400)
    try:
        n = max(2, min(8, int(d.get("n") or 4)))
    except (TypeError, ValueError):
        n = 4
    return jres(plan_video(p, n))


@app.route("/api/video/img")
def api_video_img():
    """Fetch one picture for the video through the server, so the page can draw it without browser security blocks."""
    if not token_ok():
        return Response("forbidden", status=403)
    p = str(request.args.get("p") or "").strip()[:500]
    if not p:
        return Response("no prompt", status=400)
    try:
        w = max(256, min(1280, int(request.args.get("w", 576))))
        h = max(256, min(1280, int(request.args.get("h", 1024))))
        seed = int(request.args.get("s", 1))
    except ValueError:
        return Response("bad numbers", status=400)
    from urllib.parse import quote
    last = "no picture"
    for attempt in range(2):
        url = IMAGE_URL.replace("{prompt}", quote(p + VIDEO_STYLE)).replace("{seed}", str(seed + attempt * 7919))
        url = re.sub(r"width=\d+", "width=%d" % w, url)
        url = re.sub(r"height=\d+", "height=%d" % h, url)
        try:
            r = requests.get(url, timeout=100, headers={"User-Agent": "Mozilla/5.0"})
            ct = r.headers.get("content-type", "")
            if r.status_code == 200 and ct.startswith("image/") and 2000 < len(r.content) < 8_000_000:
                resp = Response(r.content, mimetype=ct.split(";")[0])
                resp.headers["Cache-Control"] = "no-store"
                return resp
            last = "image service said HTTP %s" % r.status_code
        except Exception as e:
            last = type(e).__name__
    return Response(last, status=502)


# ======================= IN-APP BROWSER (browser.py): reader view of web pages =======================
# Your server fetches the page, removes scripts/ads/forms and shows clean text and pictures inside XEROX.
# Sites that need logging in or heavy scripts (YouTube, Facebook, banking) cannot be shown this way.
READER_CSS = ("body{margin:0;padding:14px;background:#12141a;color:#e6e6e6;font:16px/1.65 system-ui,-apple-system,Roboto,sans-serif;word-break:break-word}"
              "a{color:#8be9fd}img{max-width:100%;height:auto;border-radius:6px}h1,h2,h3{line-height:1.25}"
              "pre,code{background:#1d2029;border-radius:4px;padding:2px 5px;white-space:pre-wrap}pre{padding:10px}"
              "blockquote{border-left:3px solid #44475a;margin:0;padding-left:12px;color:#b8bcc8}"
              "table{border-collapse:collapse;display:block;overflow-x:auto}td,th{border:1px solid #333;padding:4px 8px}"
              ".src{color:#8a8f9c;font-size:12px;margin:0 0 10px}")
READER_OK = {"a", "p", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "pre", "code", "blockquote", "table", "thead", "tbody", "tr", "td",
             "th", "img", "br", "hr", "strong", "b", "em", "i", "figure", "figcaption", "span", "div", "section", "article", "main", "header",
             "footer", "small", "sup", "sub", "dl", "dt", "dd"}
READER_DROP = ["script", "style", "noscript", "iframe", "object", "embed", "form", "input", "button", "select", "textarea", "svg", "canvas",
               "nav", "aside", "link", "meta", "video", "audio", "source", "template", "head", "title"]


def reader_page(title, body, source=""):
    html = ("<!doctype html><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<meta name='referrer' content='no-referrer'><title>" + str(escape(title)) + "</title><style>" + READER_CSS + "</style>"
            + ("<p class='src'>" + str(escape(source)) + "</p>" if source else "") + body)
    resp = Response(html, mimetype="text/html")
    resp.headers["Content-Security-Policy"] = "default-src 'none'; img-src * data:; style-src 'unsafe-inline'"
    return resp


def safe_url(u):
    """Only public http(s) addresses: never this phone, your wifi network or internal addresses."""
    try:
        p = urlparse(u)
        if p.scheme not in ("http", "https") or not p.hostname:
            return False
        for info in socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80)):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
                return False
        return True
    except Exception:
        return False


def fetch_page(url):
    for _ in range(6):
        if not safe_url(url):
            raise ValueError("That address cannot be opened here.")
        r = requests.get(url, headers=HEADERS, timeout=15, allow_redirects=False)
        if r.is_redirect and r.headers.get("location"):
            url = urljoin(url, r.headers["location"])
            continue
        return r, url
    raise ValueError("Too many redirects.")


@app.route("/browse")
def browse():
    url = request.args.get("url", "").strip()
    if url and not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    try:
        r, final = fetch_page(url)
        ctype = (r.headers.get("content-type") or "").lower()
        if ctype and "html" not in ctype:
            return reader_page("File", "<p>This is a file (" + str(escape(ctype.split(";")[0])) + "), not a web page. "
                               "Use the chrome button above to open or download it.</p>", url)
        soup = BeautifulSoup(r.content[:2000000], "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else final
        root = soup.find("article") or soup.find("main") or soup.find(id="content") or soup.body or soup
        for t in root.find_all(READER_DROP):
            t.decompose()
        for t in list(root.find_all(True)):
            if t.name not in READER_OK:
                t.unwrap()
                continue
            attrs = {}
            if t.name == "a":
                ab = urljoin(final, t.get("href", "") or "")
                if ab.startswith(("http://", "https://")):
                    attrs["href"] = "/browse?url=" + quote(ab, safe="")
            elif t.name == "img":
                ab = urljoin(final, t.get("src") or t.get("data-src") or "")
                if not ab.startswith(("http://", "https://")):
                    t.decompose()
                    continue
                attrs = {"src": ab, "alt": (t.get("alt") or "")[:200]}
            t.attrs = attrs
        body = root.decode_contents() if hasattr(root, "decode_contents") else str(root)
        if len(body.strip()) < 40:
            body = "<p>Nothing readable on this page. It may need scripts or a login. Use the chrome button above.</p>"
        return reader_page(title, body[:1500000], final)
    except Exception as e:
        return reader_page("Could not open", "<p>Could not open this page (" + str(escape(str(e)))[:160] + ").</p>"
                           "<p>Sites like YouTube, Facebook and banks cannot be shown inside XEROX. Use the chrome button above.</p>")


# ======================= CODE WRITER (save / run scripts the AI writes) =======================
# Scripts you save go in the xerox_projects folder next to xerox.py.
# save and run only work from the XEROX page itself (they need a secret token that changes every time the server starts).
PROJECTS_DIR = os.path.join(_kd, "xerox_projects")
XTOKEN = secrets.token_hex(16)
RUN_TIMEOUT = 20
PY_ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")  # prints never crash on emoji/accents
CODE_EXT = (".py", ".html", ".js", ".css", ".json", ".txt", ".md", ".sh")
LANG_OF = {".py": "python", ".html": "html", ".js": "javascript", ".css": "css", ".json": "json", ".txt": "text", ".md": "markdown", ".sh": "bash"}
CODING_RULES = (
    "\n\nWRITING CODE: when the user asks for a script, app, page or any code, reply with the COMPLETE working code in ONE fenced code block "
    "with the language name (```python or ```html), then 2 to 4 short plain sentences on how to run it on an Android phone "
    "(Python: Pydroid 3; web page: save as .html and open it in XEROX or Chrome). Never use placeholders or '...' in code: write the whole file, "
    "with short comments. For Python on Pydroid 3 prefer the standard library plus requests, flask and Pillow, and avoid input() and desktop windows. "
    "If the request is unclear, make a sensible choice and say what you assumed. When the user is changing a saved file, send the full updated file. "
    "Fenced code blocks are allowed for code only; everything else stays plain text.")


IMAGE_RULES = ("\n\nIMAGES: XEROX CAN read and understand photos. The user attaches one with the image button under the chat, chooses a photo, "
               "then presses send. NEVER say you cannot read or see images. If this message has no photo and the user talks about one, "
               "tell them to tap image, pick the photo, and press send.")
LAST_IMG = {"data": None, "t": 0.0}
IMG_REF = re.compile(r"\b(image|photo|picture|pic|screenshot|it|this|that)\b.*\b(say|says|show|shows|mean|means|about|read|solve|answer|explain|describe|written|text|is|are)\b|"
                     r"\b(read|solve|describe|explain|answer|translate)\b.*\b(it|this|that|image|photo|picture|question|text)\b|\bwhat('?s| is) (in|on) (it|this|that|the)\b|\bthe (question|text|image|photo|picture)\b")


def safe_name(name):
    name = re.sub(r"[^\w.\-]", "_", os.path.basename(str(name or "")))[:60].lstrip(".")
    if not name.lower().endswith(CODE_EXT):
        name = (name or "script") + ".txt"
    return name


def token_ok():
    return secrets.compare_digest(request.headers.get("X-Xerox-Token", "").encode("utf-8", "replace"), XTOKEN.encode("utf-8"))


def list_projects():
    try:
        return sorted(f for f in os.listdir(PROJECTS_DIR) if f.lower().endswith(CODE_EXT) and not f.startswith("_run_"))
    except Exception:
        return []


def read_project(name):
    try:
        with open(os.path.join(PROJECTS_DIR, safe_name(name)), encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception:
        return None


def jres(d, code=200):
    return Response(json.dumps(d), status=code, mimetype="application/json")


@app.route("/api/code/save", methods=["POST"])
def api_code_save():
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        return jres({"ok": False, "error": "Bad request."}, 400)
    if not token_ok():
        return jres({"ok": False, "error": "Reload the XEROX page and try again."}, 403)
    name, code = safe_name(d.get("name")), str(d.get("code", ""))[:200000]
    try:
        os.makedirs(PROJECTS_DIR, exist_ok=True)
        with open(os.path.join(PROJECTS_DIR, name), "w", encoding="utf-8") as f:
            f.write(code)
        return jres({"ok": True, "name": name})
    except Exception:
        return jres({"ok": False, "error": "Could not save the file on this phone."})


@app.route("/api/code/run", methods=["POST"])
def api_code_run():
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        return jres({"error": "Bad request."}, 400)
    if not token_ok():
        return jres({"error": "Reload the XEROX page and try again."}, 403)
    code = str(d.get("code", ""))[:200000]
    try:
        os.makedirs(PROJECTS_DIR, exist_ok=True)
        tmp = os.path.join(PROJECTS_DIR, "_run_%s.py" % secrets.token_hex(4))  # own file per run: two runs cannot clash
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(code)
        try:
            r = subprocess.run([sys.executable, tmp], capture_output=True, text=True, errors="replace", timeout=RUN_TIMEOUT,
                               cwd=PROJECTS_DIR, stdin=subprocess.DEVNULL, env=PY_ENV)
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
        return jres({"out": (r.stdout + r.stderr)[-20000:], "code": r.returncode})
    except subprocess.TimeoutExpired as e:
        out = (e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or ""))
        return jres({"out": out[-20000:], "timeout": True})
    except Exception as e:
        return jres({"error": "Could not run Python from here (" + str(e)[:120] + "). Save the file and run it from Pydroid instead."})


# ======================= TASKS (to-do list + jobs XEROX codes, runs and fixes by itself) =======================
# A "job" is something you ask XEROX AI to do with code. It writes a Python script, runs it, and if there is an error
# it reads the error, fixes the script and tries again (up to 6 tries, up to 30 minutes each). Scripts are saved as task_N.py in xerox_projects.
# Everything is stored in xerox_tasks.json next to xerox.py, so it is still there after a restart.
TASKS_FILE = os.path.join(_kd, "xerox_tasks.json")
TASK_TRIES = 6
JOB_TIMEOUT = 1800  # seconds one run of a job may take (30 minutes). Raise it for bigger jobs.
TASK_VERIFY = True  # after a clean run, the AI checks the output really does the task; if not it rewrites the script
TASK_STOP = threading.Event()
TASK_PROC = {"p": None}
TASK_LOCK = threading.Lock()
try:
    with open(TASKS_FILE, encoding="utf-8") as _f:
        TASKS = [x for x in json.load(_f) if isinstance(x, dict)]
except Exception:
    TASKS = []
for _t in TASKS:
    if isinstance(_t, dict) and _t.get("status") == "running":
        _t["status"], _t["note"] = "failed", "XEROX was restarted while this job was running."
TASK_SYSTEM = (
    "You are the coding engine inside XEROX, running on an Android phone with Pydroid 3 (Python 3). Write ONE complete Python script that does the task. "
    "Rules: reply with exactly one ```python code block and nothing else; use only the standard library and requests; no input(); no windows or GUI; "
    "the script may run for up to 30 minutes, so big tasks are fine: split the work into small functions and steps, print a short progress line after each step "
    "using print(..., flush=True), and finish by printing a clear summary of the result; save any files in the current folder and print their names. "
    "Make it robust: wrap each step in try/except so one failure does not kill the whole job, give every network call a timeout and retry it up to 3 times, "
    "write results to disk as you go, never loop forever, never use a library that is not in the standard library or requests, and double-check "
    "edge cases (empty data, missing files, bad input) before you finish. The code must be complete: no placeholders, no '...', no TODO.")
VERIFY_SYSTEM = ("You check the work of a script on an Android phone. You get the task and the script's output. Reply with the single word OK if the output "
                 "shows the task was actually done, or NO followed by one short sentence saying what is missing or wrong. Be fair: judge only from the task and the output.")
def extract_code(txt):
    """Get the Python out of an AI reply. Reads the fences line by line, prefers python blocks, picks the longest,
    and still works if the reply was cut off before the closing fence or has no fences at all."""
    blocks, cur, lang = [], None, ""
    for line in (txt or "").splitlines():
        m = re.match(r"^\s*```\s*([\w+-]*)\s*$", line)
        if m:
            if cur is None:
                cur, lang = [], m.group(1).lower()
            else:
                blocks.append((lang, "\n".join(cur)))
                cur = None
        elif cur is not None:
            cur.append(line)
    if cur:  # reply was cut off: keep what was written
        blocks.append((lang, "\n".join(cur)))
    if not blocks:  # fence not on its own line, e.g. "Here: ```python ... ```"
        mm = re.search(r"```[\w+-]*[ \t]*\r?\n(.*?)(?:```|$)", txt or "", re.S)
        if mm:
            blocks.append(("python", mm.group(1)))
    py = [c for l, c in blocks if l in ("python", "python3", "py", "")]
    pick = py or [c for l, c in blocks]
    return (max(pick, key=len) if pick else (txt or "")).strip()


def tasks_save():
    _save_json(TASKS_FILE, TASKS)


def task_add(text, kind="todo"):
    t = {"id": max([x.get("id", 0) for x in TASKS] + [0]) + 1, "text": str(text).strip()[:600],
         "kind": kind if kind in ("job", "project") else "todo", "status": "queued" if kind in ("job", "project") else "open",
         "steps": [], "note": "", "made": time.strftime("%Y-%m-%d %H:%M")}
    TASKS.append(t)
    while len(TASKS) > 60:
        TASKS.remove(next((x for x in TASKS if x.get("status") != "running"), TASKS[0]))
    tasks_save()
    return t


def tasks_text():
    if not TASKS:
        return "Your list is empty. Say: todo: buy bread. Or give me a coding job in the XEROX AI window like this: task: write a script that prints the first 20 prime numbers."
    return "Your tasks:\n" + "\n".join("- " + ("[x] " if t.get("status") == "done" else "[ ] ") + t.get("text", "") +
                                       (" (" + t.get("kind", "") + ": " + t.get("status", "") + ")" if t.get("kind") in ("job", "project") else "") for t in TASKS[-15:]) + \
        "\nOpen the tasks app to see results."


PRO_LAST = {"err": "", "ok": 0, "fail": 0}
BUILD = "2026-12-05a"


def pro_on():
    return bool(PRO_KEY) and PRO_MODE != "off"


def _err_text(d, code):
    e = d.get("error") if isinstance(d, dict) else None
    return str(e.get("message") if isinstance(e, dict) else (e or "HTTP %s" % code))[:200]


def _ask_anthropic(key, model, system, msgs, max_tokens, timeout):
    r = requests.post("https://api.anthropic.com/v1/messages",
                      headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                      json={"model": model, "max_tokens": max_tokens, "system": system, "messages": msgs}, timeout=timeout)
    try:
        d = r.json()
    except ValueError:
        return None, "The AI service sent a strange answer (HTTP %s). Try again." % r.status_code
    if r.status_code != 200:
        return None, _err_text(d, r.status_code)
    return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text").strip(), None


FREE_LIVE = {"t": 0.0, "ids": []}
FREE_LAST = {"model": "", "tried": []}


def live_free_models():
    """Ask OpenRouter which free text models exist right now (no key needed). Cached for 6 hours."""
    if time.time() - FREE_LIVE["t"] < 21600 and FREE_LIVE["ids"]:
        return FREE_LIVE["ids"]
    try:
        d = requests.get("https://openrouter.ai/api/v1/models", timeout=20).json().get("data", [])
        ok = []
        for m in d:
            p, a = m.get("pricing") or {}, m.get("architecture") or {}
            if (str(m.get("id", "")).endswith(":free") and str(p.get("prompt")) in ("0", "0.0") and str(p.get("completion")) in ("0", "0.0")
                    and "text" in (a.get("input_modalities") or ["text"]) and "text" in (a.get("output_modalities") or ["text"])):
                ok.append((int(m.get("context_length") or 0), m["id"]))
        FREE_LIVE["ids"] = [i for _, i in sorted(ok, reverse=True)[:8]]
        FREE_LIVE["t"] = time.time()
    except Exception:
        pass
    return FREE_LIVE["ids"]


def _ask_openai(system, msgs, max_tokens, timeout):
    """Free-model chain: main model first, then the fallbacks, then OpenRouter's live free list. First good answer wins."""
    models = [AI_MODEL]
    if "openrouter.ai" in AI_URL:
        models += [m.strip() for m in str(AI_FALLBACKS).split(",") if m.strip()]
    models = list(dict.fromkeys(models))
    i, err, live = 0, "no answer", False
    FREE_LAST["tried"] = []
    while i < len(models):
        model = models[i]
        i += 1
        FREE_LAST["tried"].append(model)
        try:
            r = requests.post(AI_URL, headers={"Authorization": "Bearer " + AI_KEY, "Content-Type": "application/json"},
                              json={"model": model, "max_tokens": max_tokens, "messages": [{"role": "system", "content": system}] + msgs},
                              timeout=timeout if i == 1 else min(timeout, 60))
            try:
                d = r.json()
            except ValueError:
                d = None
            if r.status_code == 200 and isinstance(d, dict) and d.get("choices"):
                txt = (d["choices"][0].get("message", {}).get("content") or "").strip()
                if txt:
                    FREE_LAST["model"] = model
                    return txt, None
                err = model + " sent an empty reply"
            else:
                err = _err_text(d, r.status_code)
                if r.status_code in (401, 403) and i == 1 and "openrouter.ai" in AI_URL:
                    return None, "The AI key was refused (" + err + "). Check AI_KEY in xerox_keys.json."
        except requests.exceptions.Timeout:
            err = model + " took too long"
        except Exception:
            err = "Could not reach the AI. Check your internet connection."
            if i == 1:
                break  # no internet: trying more models will not help
        if i >= len(models) and not live and "openrouter.ai" in AI_URL:
            live = True
            models += [m for m in live_free_models() if m not in models]
    return None, err


def call_llm(system, msgs, max_tokens=3000, timeout=90, pro=False):
    """One place that talks to the AI. pro=True tries Claude first; if Claude fails (no credit, busy, bad key)
    the normal model answers instead, so XEROX never goes silent. Returns (text, error)."""
    if pro and pro_on():
        try:
            txt, err = _ask_anthropic(PRO_KEY, PRO_MODEL, system, msgs, max_tokens, timeout)
        except requests.exceptions.Timeout:
            txt, err = None, "Claude took too long"
        except Exception:
            txt, err = None, "could not reach Claude"
        if not err and txt:
            PRO_LAST["ok"] += 1
            PRO_LAST["err"] = ""
            return txt, None
        PRO_LAST["fail"] += 1
        PRO_LAST["err"] = err or "empty reply"
        print("XEROX: Claude failed (%s), using the normal model instead." % PRO_LAST["err"], flush=True)
    if not AI_KEY:
        return None, NOKEY
    try:
        if AI_PROVIDER == "anthropic":
            txt, err = _ask_anthropic(AI_KEY, AI_MODEL, system, msgs, max_tokens, timeout)
        else:
            txt, err = _ask_openai(system, msgs, max_tokens, timeout)
        return txt, err
    except requests.exceptions.Timeout:
        return None, "The AI took too long to answer."
    except Exception:
        return None, "Could not reach the AI. Check your internet connection."


HTTP = requests.Session()  # one kept-open connection: saves a slow new handshake on every message
FAST = {"model": ""}  # the free model that answered quickest last time; voice tries it first
VOICE_RULES = ("\n\nVOICE MODE: your answer is spoken aloud right now in a live conversation. Answer in one to three short, natural "
               "spoken sentences. Start with the answer itself, no preamble. No lists, markdown, links or emoji. "
               "Only if the user asks for code or something long: say in one sentence what you made, then give the full text (it appears in the chat).")


def _sse(r):
    """Yield the JSON objects of a server-sent-events reply, one by one, as they arrive."""
    for raw in r.iter_lines():
        if not raw:
            continue
        line = raw.decode("utf-8", "replace").strip()
        if not line.startswith("data:"):
            continue
        body = line[5:].strip()
        if body == "[DONE]":
            return
        try:
            yield json.loads(body)
        except ValueError:
            continue


def _stream_anthropic(key, model, system, msgs, max_tokens):
    r = HTTP.post("https://api.anthropic.com/v1/messages",
                  headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                  json={"model": model, "max_tokens": max_tokens, "system": system, "messages": msgs, "stream": True},
                  stream=True, timeout=(8, 30))
    try:
        if r.status_code != 200:
            try:
                d = r.json()
            except ValueError:
                d = {}
            raise RuntimeError(_err_text(d, r.status_code))
        for ev in _sse(r):
            t = ev.get("type")
            if t == "content_block_delta":
                x = (ev.get("delta") or {}).get("text")
                if x:
                    yield x
            elif t == "error":
                raise RuntimeError(_err_text(ev, 200))
    finally:
        r.close()


def _stream_openai(system, msgs, max_tokens, voice):
    """Free-model chain, streaming. A model that gives no words in a few seconds is skipped (voice: 7 s)."""
    models = [AI_MODEL]
    if "openrouter.ai" in AI_URL:
        models += [m.strip() for m in str(AI_FALLBACKS).split(",") if m.strip()]
    pre = [m for m in ((VOICE_MODEL, FAST["model"]) if voice else ()) if m]
    models = list(dict.fromkeys(pre + models))
    wait, limit = (7, 4) if voice else (25, 99)
    i, err, live, fatal = 0, "no answer", False, None
    FREE_LAST["tried"] = []
    while True:
        if i >= len(models) and not live and not voice and "openrouter.ai" in AI_URL:
            live = True
            models += [m for m in live_free_models() if m not in models]
        if i >= len(models) or i >= limit:
            break
        model = models[i]
        i += 1
        FREE_LAST["tried"].append(model)
        started, r, cur = False, None, None
        try:
            r = HTTP.post(AI_URL, headers={"Authorization": "Bearer " + AI_KEY, "Content-Type": "application/json"},
                          json={"model": model, "max_tokens": max_tokens, "stream": True,
                                "messages": [{"role": "system", "content": system}] + msgs},
                          stream=True, timeout=(6, wait))
            if r.status_code != 200:
                try:
                    d = r.json()
                except ValueError:
                    d = {}
                cur = _err_text(d if isinstance(d, dict) else {}, r.status_code)
                if r.status_code in (401, 403) and i == 1 and "openrouter.ai" in AI_URL:
                    fatal = "The AI key was refused (" + cur + "). Check AI_KEY in xerox_keys.json."
            else:
                t0 = time.time()
                for d in _sse(r):
                    if d.get("error"):
                        cur = _err_text(d, 200)
                        break
                    ch = d.get("choices") or [{}]
                    x = ((ch[0] or {}).get("delta") or {}).get("content")
                    if x:
                        if not started:
                            started = True
                            FREE_LAST["model"] = model
                            if voice:
                                FAST["model"] = model
                        yield x
                    elif not started and time.time() - t0 > wait:
                        cur = model + " took too long"
                        break
                if started:
                    return
                cur = cur or (model + " sent an empty reply")
        except requests.exceptions.Timeout:
            if started:
                return
            cur = model + " took too long"
        except requests.exceptions.RequestException:
            if started:
                return
            cur = "Could not reach the AI. Check your internet connection."
            if i == 1:
                err = cur
                break
        finally:
            if r is not None:
                r.close()
        err = cur or err
        if fatal:
            break
    raise RuntimeError(fatal or err)


class StreamJob:
    """A chat question for the AI, answered word by word instead of all at once."""

    def __init__(self, system, msgs, pro, voice, max_tokens):
        self.system, self.msgs, self.pro, self.voice, self.max_tokens = system, msgs, pro, voice, max_tokens

    def run(self):
        got = False
        if self.pro and pro_on():
            try:
                for x in _stream_anthropic(PRO_KEY, PRO_MODEL, self.system, self.msgs, self.max_tokens):
                    got = True
                    yield x
                if got:
                    PRO_LAST["ok"] += 1
                    PRO_LAST["err"] = ""
                    return
                PRO_LAST["err"] = "empty reply"
            except Exception as e:
                if got:
                    return
                PRO_LAST["err"] = str(e)[:200] or "could not reach Claude"
            PRO_LAST["fail"] += 1
            print("XEROX: Claude failed (%s), using the normal model instead." % PRO_LAST["err"], flush=True)
        if not AI_KEY:
            raise RuntimeError(NOKEY)
        if AI_PROVIDER == "anthropic":
            yield from _stream_anthropic(AI_KEY, AI_MODEL, self.system, self.msgs, self.max_tokens)
        else:
            yield from _stream_openai(self.system, self.msgs, self.max_tokens, self.voice)


def stream_reply(job, msg):
    """Send the AI's words to the page as they are written (one JSON line each), then log the chat."""
    @stream_with_context
    def gen():
        parts = []
        try:
            try:
                for x in job.run():
                    parts.append(x)
                    yield json.dumps({"d": x}) + "\n"
            except Exception as e:
                if not parts:
                    m = str(e) or "no answer"
                    m = m if m.startswith(("Could not reach", "The AI", "No AI key")) else "AI error: " + m
                    parts.append(m)
                    yield json.dumps({"d": m}) + "\n"
            if not parts:
                parts.append("(empty reply)")
                yield json.dumps({"d": parts[0]}) + "\n"
            yield json.dumps({"end": 1, "full": scrub("".join(parts)).strip()}) + "\n"
        finally:
            text = scrub("".join(parts)).strip()
            if text and msg.strip():
                log_add("user", msg)
                log_add("assistant", text)
    return Response(gen(), mimetype="application/x-ndjson", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


HARD_RE = re.compile(r"\b(code|script|program|function|class|bug|debug|error|fix|write|essay|story|explain|why|how does|how do|solve|calculate|prove|"
                     r"analy[sz]e|compare|plan|translate|summari[sz]e|maths?|algorithm|step by step|difficult|hard|detailed|html|python|flask|api)\b")


def want_pro(msg, force=None):
    if not pro_on():
        return False
    if force is not None:
        return force
    if PRO_MODE == "always":
        return True
    return len(msg.split()) > 25 or "```" in msg or bool(HARD_RE.search(msg.lower()))


def llm_once(system, user, max_tokens=6000):
    """Used by tasks and projects: always the powerful model when one is set up."""
    if not AI_KEY and not pro_on():
        return None, NOKEY
    return call_llm(system, [{"role": "user", "content": user}], max_tokens, 150, pro=True)


def run_py(path):
    try:
        r = subprocess.run([sys.executable, path], capture_output=True, text=True, timeout=RUN_TIMEOUT, cwd=PROJECTS_DIR, stdin=subprocess.DEVNULL, env=PY_ENV, errors="replace")
        return (r.stdout + r.stderr), r.returncode, False
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return out, -1, True
    except Exception as e:
        return "Could not run Python from here: " + str(e)[:150], -1, False


def kill_task():
    p = TASK_PROC.get("p")
    if p and p.poll() is None:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass


def run_live(path, step, limit, cwd=None):
    try:
        p = subprocess.Popen([sys.executable, "-u", path], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                             cwd=cwd or PROJECTS_DIR, stdin=subprocess.DEVNULL, start_new_session=True, env=PY_ENV)
    except Exception as e:
        step["out"] = "Could not run Python from here: " + str(e)[:150]
        return -1, False
    TASK_PROC["p"] = p
    acc = [""]

    def reader():
        for line in p.stdout:
            acc[0] = (acc[0] + line)[-6000:]
            step["out"] = acc[0]
    th = threading.Thread(target=reader, daemon=True)
    th.start()
    t0, to = time.time(), False
    while p.poll() is None:
        if TASK_STOP.is_set():
            kill_task()
            break
        if time.time() - t0 > limit:
            to = True
            kill_task()
            break
        time.sleep(0.3)
    th.join(3)
    TASK_PROC["p"] = None
    return (p.returncode if p.returncode is not None else -1), to


def short_err(out):
    lines = [x.strip() for x in (out or "").strip().splitlines() if x.strip()]
    return (lines[-1] if lines else "no output")[:160]


def verify_task(task, out):
    """Ask the AI if the output really shows the task was done. Returns (ok, why). If the AI cannot answer, accept."""
    txt, err = llm_once(VERIFY_SYSTEM, "Task: " + task + "\n\nScript output (end of it):\n" + (out or "(nothing printed)")[-3000:], 300)
    first = (txt or "").strip()
    if err or not first:
        return True, ""
    if first.upper().startswith("NO"):
        return False, (first[2:].strip(" :-.,") or "the output does not show the task was done")[:300]
    return True, ""


def work_task(t):
    try:
        os.makedirs(PROJECTS_DIR, exist_ok=True)
        prev_code = prev_out = prev_why = ""
        past = []  # one line per earlier failed try, so the AI does not repeat the same mistake
        for n in range(TASK_TRIES):
            t["try"], t["phase"] = n + 1, "writing"
            if n == 0:
                user = "Task: " + t["text"]
            else:
                user = ("Task: " + t["text"] + "\n\nYour previous script:\n```python\n" + prev_code[:14000] + "\n```\nIt " + prev_why + ". Its output was:\n```\n" +
                        prev_out[-3000:] + "\n```\n")
                if len(past) > 1:
                    user += "Earlier tries failed like this, so do NOT repeat them:\n" + "\n".join("- " + p for p in past[:-1]) + "\n"
                if "ModuleNotFoundError" in prev_out or "No module named" in prev_out:
                    user += "That module is not installed on this phone. Use only the standard library and requests.\n"
                user += "Fix the problem and send the complete corrected script."
            txt, err = llm_retry(TASK_SYSTEM, user)
            if TASK_STOP.is_set():
                t["status"], t["note"] = "failed", "Stopped by you."
                break
            if err or not (txt or "").strip():
                t["status"], t["note"] = "failed", "The AI did not answer: " + str(err or "empty reply")
                break
            code = extract_code(txt)
            path = os.path.join(PROJECTS_DIR, "task_%d.py" % t["id"])
            with open(path, "w", encoding="utf-8") as f:
                f.write(code)
            step = {"code": code[:20000], "out": "", "rc": None, "timeout": False}
            t["steps"].append(step)
            try:
                compile(code, path, "exec")  # catch typos and cut-off replies before spending any run time
            except (SyntaxError, ValueError) as e:
                step["out"], step["rc"] = "Syntax error before running: %s (line %s)" % (getattr(e, "msg", e), getattr(e, "lineno", "?")), 1
                prev_code, prev_out, prev_why = code, step["out"], "has a syntax error and could not start"
                past.append("syntax error: " + step["out"][-120:])
                tasks_save()
                continue
            t["phase"] = "running"
            rc, to = run_live(path, step, JOB_TIMEOUT)
            step["rc"], step["timeout"] = rc, to
            tasks_save()
            if TASK_STOP.is_set():
                t["status"], t["note"] = "failed", "Stopped by you."
                break
            if rc == 0 and not to:
                ok, why = True, ""
                if TASK_VERIFY and n < TASK_TRIES - 1:
                    t["phase"] = "checking"
                    tasks_save()
                    ok, why = verify_task(t["text"], step["out"])
                    if TASK_STOP.is_set():
                        t["status"], t["note"] = "failed", "Stopped by you."
                        break
                if ok:
                    secs = int(time.time() - t.get("started", time.time()))
                    t["status"], t["note"] = "done", "Script saved as task_%d.py in xerox_projects. Took %ds." % (t["id"], secs)
                    if n:
                        t["note"] += " Fixed after %d tries." % (n + 1)
                    break
                step["out"] += "\n[checker: " + why + "]"
                prev_code, prev_out, prev_why = code, step["out"], "ran without errors, but a checker says the result is not right (" + why + ")"
                past.append("ran but was wrong: " + why[:120])
                continue
            prev_code, prev_out = code, step["out"]
            prev_why = ("was stopped after %d seconds because it ran too long" % JOB_TIMEOUT) if to else "ended with an error"
            past.append(("too slow: " if to else "error: ") + short_err(step["out"]))
        else:
            last = t["steps"][-1] if t["steps"] else {}
            if last.get("rc") == 0 and not last.get("timeout"):
                t["status"], t["note"] = "done", "The script ran without errors on the last try, but a check was not sure it did everything. Read the output below."
            else:
                t["status"], t["note"] = "failed", "Still failing after %d tries. The last error is below." % TASK_TRIES
    except Exception as e:
        t["status"], t["note"] = "failed", "Something went wrong: " + str(e)[:150]
    finally:
        t["phase"] = ""
        if t.get("status") == "running":
            t["status"] = "failed"
            t["note"] = t.get("note") or "The job stopped unexpectedly."
        tasks_save()
        if TASK_LOCK.locked():
            TASK_LOCK.release()


def start_task(t):
    if not TASK_LOCK.acquire(blocking=False):
        return False
    TASK_STOP.clear()
    t["status"], t["steps"], t["note"] = "running", [], ""
    t["try"], t["max"], t["phase"], t["started"] = 0, TASK_TRIES, "writing", time.time()
    if t["kind"] == "project":
        t["plan"], t["files"], t["entry"], t["step"], t["livebox"], t["phase"] = [], [], "", 0, {"out": ""}, "planning"
    tasks_save()
    try:
        threading.Thread(target=work_project if t["kind"] == "project" else work_task, args=(t,), daemon=True).start()
    except Exception:
        t["status"], t["note"] = "failed", "Could not start the job."
        TASK_LOCK.release()
        return False
    return True


# ======================= BIG PROJECTS (plan -> write files step by step -> test -> fix) =======================
# "project: build a ..." makes XEROX plan the work, write the files one step at a time into its own folder
# (xerox_projects/proj_N_name), run the Python check each step creates, and fix errors before moving on.
PROJECT_RUN_TIMEOUT = 120   # seconds one test run may take
PROJECT_MAX_STEPS = 8
PROJECT_FIXES = 3           # fix attempts per step
PROJ_EXT = CODE_EXT + (".csv", ".sql", ".yml", ".yaml", ".svg")
PLAN_SYSTEM = (
    "You are the project planner inside XEROX, running on an Android phone with Pydroid 3. Reply with ONLY a JSON object, no other text: "
    '{"name":"short-folder-name","steps":[{"title":"short title","goal":"what this step builds and which files"}]}. '
    "Use 2 to 8 steps. The project can be Python (standard library and requests only, no windows, no input()) or plain HTML/CSS/JavaScript files. "
    "Step 1 must build a small working core; later steps add features one at a time. Keep every step small enough to write in one reply.")
BUILD_SYSTEM = (
    "You are the coding engine inside XEROX, building a project one step at a time on an Android phone (Pydroid 3, Python 3 with the standard library and requests, "
    "or plain HTML/CSS/JavaScript). Write the files for the CURRENT step only. Output format and nothing else: for every file write the line "
    "=== FILE: relative/path.ext === then the COMPLETE file content, then the line === END FILE ===. Always give the full new content of any file you create or change. "
    "Use short relative paths such as main.py or static/style.css. No explanations. "
    "After the files, if a Python file can check that the step works, add one line === RUN: path.py === (it must finish within 2 minutes, print what it checked, "
    "and exit with code 0 on success; self-checks with assert are good). If nothing can be run, leave the RUN line out.")
FILE_RE = re.compile(r"=== FILE: (.+?) ===[ \t]*\r?\n(.*?)\r?\n=== END FILE ===", re.S)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")[:30] or "project"


def proj_file(folder, rel):
    if not re.fullmatch(r"proj_\d+_[a-z0-9-]*", str(folder)):
        return None
    parts = [p for p in str(rel).replace("\\", "/").strip().lstrip("/").split("/") if p]
    if not parts or len(parts) > 4 or any(p in (".", "..") or p.startswith(".") for p in parts):
        return None
    if not parts[-1].lower().endswith(PROJ_EXT):
        return None
    base = os.path.realpath(os.path.join(PROJECTS_DIR, folder))
    full = os.path.realpath(os.path.join(base, *parts))
    return full if full.startswith(base + os.sep) else None


def parse_build(txt):
    files = []
    for rel, body in FILE_RE.findall(txt or ""):
        lines = body.split("\n")
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        files.append((rel.strip(), "\n".join(lines)))
    m = re.search(r"=== RUN: (.+?) ===", txt or "")
    return files, (m.group(1).strip() if m else "")


def parse_plan(txt):
    try:
        a, b = txt.index("{"), txt.rindex("}")
        d = json.loads(txt[a:b + 1])
        steps = [{"title": str(s.get("title", ""))[:80], "goal": str(s.get("goal", ""))[:300]}
                 for s in d.get("steps", []) if isinstance(s, dict) and s.get("title")][:PROJECT_MAX_STEPS]
        return (str(d.get("name", "project")), steps) if steps else None
    except Exception:
        return None


def project_context(t, budget=22000):
    out, used = [], 0
    for rel in t.get("files", []):
        full = proj_file(t.get("folder"), rel)
        try:
            with open(full, encoding="utf-8", errors="replace") as f:
                body = f.read()[:6000]
        except Exception:
            continue
        if used + len(body) > budget:
            out.append("--- " + rel + " (not shown, too long)")
            continue
        used += len(body)
        out.append("--- " + rel + "\n" + body)
    return "\n".join(out) or "(no files yet)"


def llm_retry(system, user):
    err = None
    for i in range(3):
        txt, err = llm_once(system, user)
        if not err and (txt or "").strip():
            return txt, None
        if TASK_STOP.is_set():
            break
        for _ in range(0 if i == 2 else 5 * 3 ** i * 2):  # wait 5s, then 15s (a free AI is often busy), but react to Stop quickly
            if TASK_STOP.is_set():
                break
            time.sleep(0.5)
    return None, err or "empty reply"


def write_project_files(t, st, files):
    done = []
    for rel, body in files:
        full = proj_file(t["folder"], rel)
        if not full or len(t["files"]) >= 30 and rel not in t["files"]:
            continue
        rel = os.path.relpath(full, os.path.realpath(os.path.join(PROJECTS_DIR, t["folder"]))).replace(os.sep, "/")
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(body[:200000])
        if rel not in t["files"]:
            t["files"].append(rel)
        if rel not in st["files"]:
            st["files"].append(rel)
        done.append(rel)
    return done


def build_step(t, i):
    st = t["plan"][i]
    outline = "\n".join("%d. %s - %s [%s]" % (n + 1, s["title"], s["goal"], s["status"]) for n, s in enumerate(t["plan"]))
    base = "Project goal: " + t["text"] + "\nPlan:\n" + outline + "\n\nCURRENT step %d of %d: %s - %s" % (i + 1, len(t["plan"]), st["title"], st["goal"])
    user = base + "\n\nFiles already in the project:\n" + project_context(t)
    txt, err = llm_retry(BUILD_SYSTEM, user)
    for attempt in range(PROJECT_FIXES + 1):
        st["tries"] = attempt + 1
        if TASK_STOP.is_set():
            return False
        if err or not (txt or "").strip():
            st["note"] = "The AI did not answer: " + str(err)
            return False
        files, runp = parse_build(txt)
        written = write_project_files(t, st, files)
        if not written:
            txt, err = llm_retry(BUILD_SYSTEM, user + "\n\nYour last reply had no files in the required format. Send the files again.")
            continue
        runfull = proj_file(t["folder"], runp) if runp else None
        if not runfull or not runfull.endswith(".py") or not os.path.isfile(runfull):
            st["note"] = ""
            return True
        t["phase"] = "testing"
        t["livebox"] = {"out": ""}
        rc, to = run_live(runfull, t["livebox"], PROJECT_RUN_TIMEOUT, os.path.join(PROJECTS_DIR, t["folder"]))
        out = t["livebox"]["out"]
        if TASK_STOP.is_set():
            return False
        if rc == 0 and not to:
            st["note"] = ("fixed after %d tries" % (attempt + 1)) if attempt else ""
            return True
        st["note"] = ("check timed out" if to else "check failed") + ": " + out[-200:].strip()
        if attempt == PROJECT_FIXES:
            return False
        t["phase"] = "fixing"
        why = ("was stopped after %d seconds because it ran too long" % PROJECT_RUN_TIMEOUT) if to else "failed"
        fix = (base + "\n\nYou wrote the files and ran " + runp + ". It " + why + ". Its output was:\n" + out[-3000:] +
               "\n\nCurrent files:\n" + project_context(t) + "\n\nSend the corrected files (full content of each changed file) and the RUN line again.")
        t["phase"] = "writing"
        txt, err = llm_retry(BUILD_SYSTEM, fix)
    return False


def work_project(t):
    try:
        os.makedirs(PROJECTS_DIR, exist_ok=True)
        t["phase"], t["plan"], t["files"], t["entry"] = "planning", [], [], ""
        txt, err = llm_retry(PLAN_SYSTEM, "Project: " + t["text"])
        if TASK_STOP.is_set():
            t["status"], t["note"] = "failed", "Stopped by you."
            return
        plan = parse_plan(txt or "")
        if not plan:
            t["status"], t["note"] = "failed", "I could not make a plan. " + (str(err) if err else "The AI answer was not a valid plan. Try again or describe the project more clearly.")
            return
        name, steps = plan
        t["folder"] = "proj_%d_%s" % (t["id"], slug(name))
        t["plan"] = [{"title": s["title"], "goal": s["goal"], "status": "pending", "note": "", "files": [], "tries": 0} for s in steps]
        os.makedirs(os.path.join(PROJECTS_DIR, t["folder"]), exist_ok=True)
        tasks_save()
        for i, st in enumerate(t["plan"]):
            st["status"], t["step"], t["phase"] = "running", i + 1, "writing"
            ok = build_step(t, i)
            tasks_save()
            if TASK_STOP.is_set():
                st["status"] = "failed"
                t["status"], t["note"] = "failed", "Stopped by you."
                return
            st["status"] = "done" if ok else "failed"
            if not ok:
                t["status"], t["note"] = "failed", "Step %d (%s) did not work after %d tries. See its note below." % (i + 1, st["title"], st["tries"])
                return
        html = [f for f in t["files"] if f.lower().endswith(".html")]
        t["entry"] = "index.html" if "index.html" in html else (html[0] if html else "")
        secs = int(time.time() - t.get("started", time.time()))
        t["status"], t["note"] = "done", "Project saved in the xerox_projects/%s folder: %d files. Took %dm %ds." % (t["folder"], len(t["files"]), secs // 60, secs % 60)
    except Exception as e:
        t["status"], t["note"] = "failed", "Something went wrong: " + str(e)[:150]
    finally:
        t["phase"] = ""
        if t.get("status") == "running":
            t["status"] = "failed"
        tasks_save()
        if TASK_LOCK.locked():
            TASK_LOCK.release()


@app.route("/p/<folder>/<path:rel>")
def project_view(folder, rel):
    full = proj_file(folder, rel)
    if not full or not os.path.isfile(full):
        return Response("Not found", 404)
    with open(full, "rb") as f:
        data = f.read()
    if request.args.get("raw"):
        ct = "text/plain; charset=utf-8"
    else:
        ct = mimetypes.guess_type(full)[0] or "text/plain"
        if ct.startswith("text/") or ct in ("application/javascript", "application/json"):
            ct += "; charset=utf-8"
    r = Response(data, content_type=ct)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Cache-Control"] = "no-store"
    # The page runs in a locked box: it cannot touch XEROX, your data or this server's API.
    r.headers["Content-Security-Policy"] = ("sandbox allow-scripts allow-forms allow-modals; default-src 'self' data: blob:; "
                                            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https:; style-src 'self' 'unsafe-inline' https:; "
                                            "img-src 'self' data: blob: https:; font-src 'self' data: https:; connect-src https:")
    return r


def task_by_id(d):
    try:
        return next((x for x in TASKS if x.get("id") == int(d.get("id"))), None)
    except Exception:
        return None


@app.route("/api/ping")
def api_ping():
    r = jres({"ok": True})
    r.headers["Cache-Control"] = "no-store"
    return r


@app.route("/api/tasks")
def api_tasks():
    r = jres({"tasks": TASKS[::-1]})
    r.headers["Cache-Control"] = "no-store"
    return r


@app.route("/api/tasks/<act>", methods=["POST"])
def api_tasks_act(act):
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        return jres({"ok": False, "error": "Bad request."}, 400)
    if not token_ok():
        return jres({"ok": False, "error": "Reload the XEROX page and try again."}, 403)
    if act == "add":
        text = str(d.get("text", "")).strip()
        if not text:
            return jres({"ok": False, "error": "Write the task first."})
        t = task_add(text, d.get("kind"))
        if t["kind"] in ("job", "project") and d.get("start"):
            if not start_task(t):
                return jres({"ok": True, "id": t["id"], "error": "Another job is still running. Tap start on this one when it finishes."})
        return jres({"ok": True, "id": t["id"]})
    t = task_by_id(d)
    if not t:
        return jres({"ok": False, "error": "That task is gone."})
    if act == "stop":
        if t.get("status") == "running":
            TASK_STOP.set()
            kill_task()
        return jres({"ok": True})
    if act == "run" and t["kind"] in ("job", "project"):
        return jres({"ok": True} if start_task(t) else {"ok": False, "error": "Another job is still running."})
    if t.get("status") == "running":
        return jres({"ok": False, "error": "Wait until it finishes."})
    if act == "toggle" and t["kind"] == "todo":
        t["status"] = "open" if t.get("status") == "done" else "done"
    elif act == "delete":
        TASKS.remove(t)
    else:
        return jres({"ok": False, "error": "Unknown action."}, 400)
    tasks_save()
    return jres({"ok": True})


# Words or phrases you do not want the AI to say. Left side is replaced by the right side in every reply.
AVOID_PHRASES = {"AI Core": "XEROX AI"}


def scrub(text):
    for bad, good in AVOID_PHRASES.items():
        text = re.sub(re.escape(bad), good, text, flags=re.I)
    return text


def status_text():
    return ("XEROX is running.\n"
            "Time: " + datetime.now().strftime("%H:%M") + "\n"
            "AI model: " + (AI_MODEL if AI_KEY else "no AI key set") + (" (last answered: " + FREE_LAST["model"] + ")" if FREE_LAST["model"] and FREE_LAST["model"] != AI_MODEL else "") + "\n"
            "Claude (powerful AI): " + ((PRO_MODEL + ", mode " + PRO_MODE + " (worked %d times, failed %d)" % (PRO_LAST["ok"], PRO_LAST["fail"]) +
                                         ((". Last problem: " + PRO_LAST["err"]) if PRO_LAST["err"] else "")) if pro_on() else "not set up (add PRO_KEY to xerox_keys.json)") + "\n"
            "Saved chat messages: " + str(total_msgs()) + "\n"
            "Things you asked me to remember: " + str(len(load_facts())) + "\n"
            "Your location: " + ("known" if LAST_GEO else "not known yet"))


def load_about():
    try:
        with open(ABOUT_FILE, encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        try:
            with open(ABOUT_FILE, "w", encoding="utf-8") as f:
                f.write(DEFAULT_ABOUT + "\n")
        except Exception:
            pass
        return DEFAULT_ABOUT


def _load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, type(default)) else default
    except Exception:
        return default


def _save_json(path, data):
    """Write to a temp file first, then swap it in, so a crash can never leave a half-written (corrupt) file."""
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


# ---- chats: every conversation is a tab. Saved in xerox_chats.json, so all of them are still there after a reload/restart.
# "log" is what the AI reads as memory (written by the server); "view" is what the screen shows (saved by the page).
CHATS_FILE = os.path.join(_kd, "xerox_chats.json")
CHATS_LOCK = threading.RLock()
MAX_CHATS, VIEW_MAX, LOG_MAX = 30, 300, 1000
CHATS = _load_json(CHATS_FILE, {})


def _new_chat(title="New chat", log=None):
    return {"id": "c" + secrets.token_hex(4), "title": title, "made": time.strftime("%Y-%m-%d %H:%M"), "log": log or [], "view": []}


def _chats_fix():
    global CHATS
    if not isinstance(CHATS, dict) or not isinstance(CHATS.get("chats"), list):
        old = _load_json(CHATLOG_FILE, [])  # older versions kept one single chat here: it becomes the first tab
        CHATS = {"active": "", "chats": [_new_chat("Chat 1", [m for m in old if isinstance(m, dict)])]}
    good = []
    for c in CHATS["chats"]:
        if isinstance(c, dict) and c.get("id"):
            c["log"] = c["log"] if isinstance(c.get("log"), list) else []
            c["view"] = c["view"] if isinstance(c.get("view"), list) else []
            c["title"] = str(c.get("title") or "New chat")[:40]
            good.append(c)
    CHATS["chats"] = good or [_new_chat()]
    if CHATS.get("active") not in [c["id"] for c in CHATS["chats"]]:
        CHATS["active"] = CHATS["chats"][-1]["id"]


_chats_fix()


def chats_save():
    with CHATS_LOCK:
        return _save_json(CHATS_FILE, CHATS)


def chat_by_id(cid=None):
    for c in CHATS["chats"]:
        if c["id"] == cid:
            return c
    return next((c for c in CHATS["chats"] if c["id"] == CHATS["active"]), CHATS["chats"][0])


def cur_chat():
    return chat_by_id(getattr(g, "cid", None) if has_request_context() else None)


def total_msgs():
    return sum(len(c["log"]) for c in CHATS["chats"])


def chat_list():
    return [{"id": c["id"], "title": c["title"], "n": len(c["view"]) or len(c["log"]), "made": c.get("made", "")} for c in CHATS["chats"]]


def log_add(role, text):
    with CHATS_LOCK:
        c = cur_chat()
        c["log"].append({"r": role, "t": str(text)[:1500], "at": datetime.now().strftime("%Y-%m-%d %H:%M")})
        del c["log"][:-LOG_MAX]
        if role == "user" and c["title"] in ("New chat",) and str(text).strip():
            c["title"] = re.sub(r"\s+", " ", str(text)).strip()[:24]
        chats_save()


def recent_history(n=24):
    return [(m["r"], m["t"][:800]) for m in cur_chat()["log"][-n:] if m.get("r") in ("user", "assistant") and m.get("t")]


def related(msg, n_recent=24, k=4):
    q = words(msg.lower())
    scored = []
    cur = cur_chat()
    older = [m for c in CHATS["chats"] if c is not cur for m in c["log"]]  # what you said in your other chats
    older += cur["log"][:-n_recent] if len(cur["log"]) > n_recent else []
    for i, m in enumerate(older):
        if m.get("r") != "user":
            continue
        s = similarity(q, words(m["t"].lower()))
        if s >= 0.45:
            scored.append((s, i))
    out = []
    for s, i in sorted(scored, reverse=True)[:k]:
        a = older[i + 1]["t"] if i + 1 < len(older) and older[i + 1].get("r") == "assistant" else ""
        out.append("[" + older[i].get("at", "") + "] user: " + older[i]["t"][:300] + ("\n  you answered: " + a[:300] if a else ""))
    return "\n".join(out)


def load_facts():
    return [str(x) for x in _load_json(FACTS_FILE, []) if str(x).strip()]


# ---- location: the page sends your GPS position with each message; the server keeps the last one ----
LOC_FILE = os.path.join(_kd, "xerox_location.json")
LAST_GEO = _load_json(LOC_FILE, {})
_PLACE = {}
LOC_RE = re.compile(r"\b(where am i|where are we|my location|my current location|current location|my coordinates|my gps|what place is this)\b")
LOC_WORDS = re.compile(r"\b(near|nearby|nearest|around|close|here|where|location|direction|directions|distance|far|weather|local|area|town|city|country|travel|route|walk|drive|map)\b")


def set_geo(g):
    try:
        lat, lon, acc = float(g["lat"]), float(g["lon"]), float(g.get("acc") or 0)
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return
        LAST_GEO.update({"lat": lat, "lon": lon, "acc": acc, "at": datetime.now().timestamp()})
        _save_json(LOC_FILE, LAST_GEO)
    except Exception:
        pass


def place_name(lat, lon):
    key = (round(lat, 3), round(lon, 3))
    if key in _PLACE:
        return _PLACE[key]
    name = ""
    try:
        r = requests.get("https://nominatim.openstreetmap.org/reverse",
                         params={"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 18},
                         headers={"User-Agent": "XEROX-phone-system/1.0 (personal use)"}, timeout=8)
        name = r.json().get("display_name", "")
    except Exception:
        pass
    if name:
        _PLACE[key] = name
    return name


def ago(sec):
    sec = max(0, int(sec))
    if sec < 90:
        return str(sec) + " seconds"
    if sec < 5400:
        return str(sec // 60) + " minutes"
    return str(round(sec / 3600, 1)) + " hours"


def where_am_i():
    g = LAST_GEO
    if not g:
        return ("I do not have your location yet. Turn on GPS on your phone, allow Location for Chrome "
                "(tap the lock icon next to the address, then Permissions), keep XEROX open, then ask me again.")
    age = datetime.now().timestamp() - g["at"]
    name = place_name(g["lat"], g["lon"])
    out = ("You are near " + name + ".") if name else "I could not look up the place name (that needs internet), but I have your coordinates."
    out += "\nGPS: %.6f, %.6f (accuracy about %d m)" % (g["lat"], g["lon"], round(g.get("acc") or 0))
    out += "\nMap: https://www.google.com/maps?q=%.6f,%.6f" % (g["lat"], g["lon"])
    out += "\nUpdated " + ago(age) + " ago." + (" This is your last known position." if age > 600 else "")
    return out


def system_prompt(msg):
    s = AI_SYSTEM.replace("{creator}", CREATOR)
    s += ("\nYou have a long-term memory: the conversation history you receive is real and carries on across restarts. "
          "Use what you know about the user naturally and only when it helps; never recite it unprompted. "
          "Never use the phrase \"AI Core\". Do not invent status reports, system details or facts about your own internals; "
          "if you do not know something about yourself, say so briefly.")
    about = load_about()
    if about:
        s += "\n\nABOUT THE USER:\n" + about
    facts = load_facts()
    if facts:
        s += "\n\nTHINGS THE USER ASKED YOU TO REMEMBER:\n" + "\n".join("- " + f for f in facts)
    if LAST_GEO and LOC_WORDS.search(msg.lower()):
        g = LAST_GEO
        pn = place_name(g["lat"], g["lon"])
        s += ("\n\nUSER'S CURRENT LOCATION (phone GPS, accuracy about " + str(round(g.get("acc") or 0)) + " m, updated "
              + ago(datetime.now().timestamp() - g["at"]) + " ago): %.6f, %.6f" % (g["lat"], g["lon"])
              + (". Place: " + pn if pn else "") + ". You cannot browse maps; use only this position and general knowledge, and say so if you do not know what is nearby.")
    s += CODING_RULES + IMAGE_RULES
    for fname in list(dict.fromkeys(re.findall(r"[\w.\-]+\.(?:py|html|js|css|json|txt|md|sh)\b", msg)))[:3]:
        body = read_project(fname) if fname in list_projects() else None
        if body is not None:
            s += "\n\nTHE USER'S SAVED FILE " + fname + ":\n```\n" + body[:12000] + "\n```"
    rel = related(msg)
    if rel:
        s += "\n\nEARLIER RELATED CONVERSATION (from past days):\n" + rel
    return s


HELP = ("Things I understand:\n"
        "- time / date\n"
        "- maths, like 12*(3+4)\n"
        "- teach: question => answer\n"
        "- forget: question\n"
        "- list (what I know)\n"
        "- search words (I point you to search.py)\n"
        "- ask: question (use the real AI)\n"
        "- write me a python script that ... (tap copy, save or run under the code)\n"
        "- my scripts / show script name.py (scripts you saved)\n"
        "- task: write a script that ... (I code it, run it, fix errors, show the result)\n"
        "- project: build a ... (I plan it, write the files step by step, test and fix)\n"
        "- todo: buy bread / my tasks (your to-do list)\n"
        "- say Hey XEROX, then your request (turn on wake: on)\n"
        "- system status (real facts about XEROX)\n"
        "- check my storage / phone temperature / phone status\n"
        "- open wifi settings (also bluetooth, battery, display, sound, location, apps...)\n"
        "- open wikipedia.org (any website address)\n"
        "- create an image of a lion in the sun (also: draw ..., make a logo for ...)\n"
        "- tap image, pick or take a photo, then send (I read the text in it and describe it)\n"
        "- where am I (your GPS position and place name)\n"
        "- remember: something (I keep it forever)\n"
        "- memory (see what I remember), forget memory 2\n"
        "- forget conversations (erase saved chat history)\n"
        "- open youtube / whatsapp / facebook / spotify / phone / messages / maps / email / google\n"
        "- set alarm 6:30 (rings while XEROX is open)\n"
        "- anything else goes to the real AI once you add AI_KEY")

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg}


def calc(expr):
    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(a) > 1e6 or abs(b) > 100):
                raise ValueError("too big")
            return OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.operand))
        raise ValueError("not maths")
    return ev(ast.parse(expr, mode="eval").body)


def load_brain():
    try:
        with open(BRAIN_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_brain(b):
    try:
        with open(BRAIN_FILE, "w", encoding="utf-8") as f:
            json.dump(b, f, ensure_ascii=False, indent=1)
        return True
    except Exception:
        return False


def words(text):
    out = {}
    for t in re.findall(r"[a-z0-9]+", text.lower()):
        if len(t) > 3 and t.endswith("s"):
            t = t[:-1]
        out[t] = 0.3 if t in STOP else 1.0
    return out


def similarity(a, b):
    dot = sum(a[t] ** 2 for t in a if t in b)
    na = sum(w ** 2 for w in a.values()) ** 0.5
    nb = sum(w ** 2 for w in b.values()) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


def ask_api(history, msg):
    force, low = None, msg.strip().lower()
    if low.startswith("pro:"):
        msg, force = msg.strip()[4:].strip(), True
    elif low.startswith("free:"):
        msg, force = msg.strip()[5:].strip(), False
    if not msg:
        return "Say something after pro: or free:"
    msgs = []
    for role, text in list(history) + [("user", msg)]:
        if not text.strip():
            continue
        if msgs and msgs[-1]["role"] == role:
            msgs[-1]["content"] += "\n" + text
        else:
            msgs.append({"role": role, "content": text})
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    if has_request_context() and getattr(g, "want_stream", False):  # answer word by word (chat page asked for it)
        voice = bool(getattr(g, "voice", False))
        mt = (1500 if HARD_RE.search(msg.lower()) else 400) if voice else 3000
        return StreamJob(system_prompt(msg) + (VOICE_RULES if voice else ""), msgs, want_pro(msg, force), voice, mt)
    txt, err = call_llm(system_prompt(msg), msgs, 3000, 90, pro=want_pro(msg, force))
    if err:
        return err if err.startswith(("Could not reach", "The AI", "No AI key")) else "AI error: " + err
    return txt or "(empty reply)"


def ask_vision(history, msg, image):
    msgs = []
    for role, text in history:
        if not text.strip():
            continue
        if msgs and msgs[-1]["role"] == role:
            msgs[-1]["content"] += "\n" + text
        else:
            msgs.append({"role": role, "content": text})
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    if msgs and msgs[-1]["role"] == "user":
        msgs.pop()
    sysmsg = (system_prompt(msg) + "\nThe user attached a photo. Read any text in it exactly, then describe what matters. "
              "If it shows a maths or school question, solve it step by step. Answer in plain text.")
    err = ""
    if pro_on() and AI_PROVIDER != "anthropic":  # Claude reads photos far better than the free models
        try:
            head, b64 = image.split(",", 1)
            media = head[5:].split(";")[0] or "image/jpeg"
            content = [{"type": "image", "source": {"type": "base64", "media_type": media, "data": b64}}, {"type": "text", "text": msg}]
            txt, perr = _ask_anthropic(PRO_KEY, PRO_MODEL, sysmsg, msgs + [{"role": "user", "content": content}], 900, 60)
            if txt and not perr:
                return txt
            PRO_LAST["err"] = perr or "empty reply"
        except Exception:
            pass
    if AI_PROVIDER == "anthropic":
        try:
            head, b64 = image.split(",", 1)
            media = head[5:].split(";")[0] or "image/jpeg"
            content = [{"type": "image", "source": {"type": "base64", "media_type": media, "data": b64}}, {"type": "text", "text": msg}]
            r = requests.post("https://api.anthropic.com/v1/messages",
                              headers={"x-api-key": AI_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                              json={"model": AI_MODEL, "max_tokens": 900, "system": sysmsg, "messages": msgs + [{"role": "user", "content": content}]},
                              timeout=60)
            d = r.json()
            if r.status_code == 200:
                return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text").strip() or "(empty reply)"
            err = str(d.get("error", {}).get("message", r.status_code))
        except Exception:
            err = "could not reach the AI"
        return "I could not read that image (" + err + ")."
    content = [{"type": "text", "text": msg}, {"type": "image_url", "image_url": {"url": image}}]
    for model in [AI_VISION_MODEL] + [m for m in VISION_FALLBACKS if m != AI_VISION_MODEL]:
        try:
            r = requests.post(AI_URL, headers={"Authorization": "Bearer " + AI_KEY, "Content-Type": "application/json"},
                              json={"model": model, "max_tokens": 900,
                                    "messages": [{"role": "system", "content": sysmsg}] + msgs + [{"role": "user", "content": content}]},
                              timeout=60)
            d = r.json()
            if r.status_code == 200:
                txt = (d["choices"][0]["message"].get("content") or "").strip()
                if txt:
                    return txt
                err = "empty reply"
                continue
            e = d.get("error")
            err = str(e.get("message") if isinstance(e, dict) else (e or r.status_code))
        except Exception:
            err = "could not reach the AI"
    return ("I could not read that image (" + err + "). Free vision models are sometimes busy: try again in a minute, "
            "or set AI_VISION_MODEL in xerox_keys.json to another model that accepts images.")


NOKEY = "No AI key yet. Create a file named xerox_keys.json next to xerox.py with: {\"AI_KEY\": \"your key\"}"


def ai_reply(msg, history=None):
    m = msg.strip()
    low = m.lower().strip(" ?!.")
    brain = load_brain()
    if not low:
        return "Say something."
    if low in ("help", "commands"):
        return HELP
    if re.fullmatch(r"(show |list |open )?(my )?(saved )?(scripts|projects|code files|code)", low):
        files = list_projects()
        return ("Your saved scripts:\n" + "\n".join("- " + f for f in files) + "\nSay: show script " + files[0]) if files else (
            "You have no saved scripts yet. Ask me to write one, then tap save under the code.")
    msc = re.match(r"^(?:show|open|view)\s+(?:script|file|code)?\s*([\w.\-]+\.(?:py|html|js|css|json|txt|md|sh))$", low)
    if msc and msc.group(1) in list_projects():
        nm = msc.group(1)
        return "```" + LANG_OF.get(os.path.splitext(nm)[1], "text") + "\n" + (read_project(nm) or "") + "\n```"
    mt = re.match(r"^(?:to-?do|note|add to my list|remember to)\s*[:\-]\s*(.+)$", m, re.I)
    if mt:
        return "Added to your list: " + task_add(mt.group(1), "todo")["text"] + "\nOpen the tasks app to see it."
    if re.fullmatch(r"(show |list |open )?(my )?(tasks|to-?dos?|to-?do list|task list)", low):
        return tasks_text()
    if re.match(r"^(task|project)\s*[:\-]", low):
        return "To give me a coding job or a big project, type it in the XEROX AI window like this: task: your request, or project: your request. I ask your permission first, then write the code, run it, fix errors and show you the result in the tasks app."
    if low in ("system status", "status", "system check"):
        return status_text()
    ms = SETTINGS_RE.match(low)
    if ms:
        return open_settings(ms.group(1))
    if len(low.split()) <= 10:
        ctx = re.search(r"\b(my|phone|device|check|how much|free|left|remaining|available)\b", low)
        if ctx and re.search(r"\b(storage|disk|free space|space left|memory space)\b", low):
            return phone_storage() + ("\n" + phone_ram() if phone_ram() else "")
        if re.search(r"\b(temperature|temp|overheating|too hot|heating)\b", low) and re.search(r"\b(phone|battery|device|cpu)\b", low):
            return phone_temp()
        if re.search(r"\b(phone|device) (status|info|health|check)\b|\bcheck (my )?phone\b", low):
            return phone_report()
    if low.startswith("ask:"):
        return ask_api(history or [], m[4:].strip()) if AI_KEY else NOKEY
    if LOC_RE.search(low):
        return where_am_i()
    if low.startswith("remember:") or low.startswith("remember that "):
        fact = m.split(":", 1)[1].strip() if low.startswith("remember:") else m[14:].strip()
        if not fact:
            return "Format: remember: something you want me to keep"
        facts = load_facts()
        facts.append(fact[:300])
        return ("I will remember that." if _save_json(FACTS_FILE, facts[-100:]) else "I could not save that to disk.")
    if low in ("memory", "what do you remember", "what do you remember about me", "my memory"):
        facts = load_facts()
        return ("I remember " + str(len(facts)) + " things you told me:\n" + "\n".join(str(i + 1) + ". " + f for i, f in enumerate(facts))
                + "\nI also keep " + str(total_msgs()) + " saved chat messages.") if facts else (
                "You have not used remember: yet. I do keep " + str(total_msgs()) + " saved chat messages.")
    if low.startswith("forget memory"):
        facts = load_facts()
        try:
            n = int(low.replace("forget memory", "").strip()) - 1
            gone = facts.pop(n)
            _save_json(FACTS_FILE, facts)
            return "Forgotten: " + gone
        except Exception:
            return "Format: forget memory 2 (use the number from memory)"
    if low in ("forget conversations", "clear conversations", "forget all chats"):
        with CHATS_LOCK:
            for c in CHATS["chats"]:
                del c["log"][:], c["view"][:]
            chats_save()
        return "Done. I erased my saved chat history."
    if low.startswith("teach:"):
        if "=>" in m:
            q, a = m[6:].split("=>", 1)
            q, a = q.strip().lower().strip(" ?!."), a.strip()
            if q and a:
                brain[q] = a
                return ("Learned. Now ask me: " + q) if save_brain(brain) else "Learned for now, but I could not save it to disk."
        return "Format: teach: question => answer"
    if low.startswith("forget:"):
        q = low[7:].strip()
        if q in brain:
            del brain[q]
            save_brain(brain)
            return "Forgotten: " + q
        return "I do not know that one."
    if low in ("list", "brain", "what do you know"):
        return ("I know " + str(len(brain)) + " things you taught me:\n" + "\n".join("- " + k for k in list(brain)[:20])) if brain else "You have not taught me anything yet."
    if low in ("hi", "hello", "hey", "yo"):
        return "Hello! Type help to see what I can do."
    if low in ("time", "what time is it", "what is the time", "what's the time"):
        return datetime.now().strftime("It is %H:%M.")
    if low in ("date", "today", "what day is it", "what is the date", "what is today"):
        return datetime.now().strftime("Today is %A, %d %B %Y.")
    if low.startswith("search "):
        return "Open search.py and type: " + low[7:]
    expr = re.sub(r"^(what is|what's|calculate|calc|solve)\s+", "", low).replace("^", "**").replace("x", "*")
    if re.fullmatch(r"[0-9+\-*/().% ]+", expr) and re.search(r"\d", expr):
        try:
            r = calc(expr)
            return str(int(r)) if float(r).is_integer() else str(round(r, 10))
        except Exception:
            return "I could not calculate that."
    q = words(low)
    best, ans = 0.0, None
    for k, v in list(SEED.items()) + list(brain.items()):
        s = similarity(q, words(k))
        if s >= best:
            best, ans = s, v
    if ans and best >= 0.5:
        return ans
    if AI_KEY:
        return ask_api(history or [], m)
    return "I do not know that yet. Teach me:\nteach: your question => the answer\n(or add AI_KEY to use a real AI)"


@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json(silent=True) or {}
    msg = str(data.get("msg") or "")[:500]
    g.cid = str(data.get("chat") or "")[:40]
    if isinstance(data.get("geo"), dict):
        set_geo(data["geo"])
    hist = recent_history(24)
    if not hist:
        hist = [("user" if h.get("r") == "u" else "assistant", str(h.get("t", ""))[:1000])
                for h in (data.get("history") or [])[-10:] if isinstance(h, dict)]
    image = data.get("image")
    if isinstance(image, str) and image.startswith("data:image/") and len(image) < 6000000:
        LAST_IMG["data"], LAST_IMG["t"] = image, time.time()
        reply = scrub(ask_vision(hist, msg or "Read this image.", image) if AI_KEY else NOKEY)
        log_add("user", "[sent an image] " + msg)
        log_add("assistant", reply)
        return Response(json.dumps({"reply": reply}), mimetype="application/json")
    if LAST_IMG["data"] and time.time() - LAST_IMG["t"] < 1800 and len(msg.split()) <= 25 and (IMG_REF.search(msg.lower()) or (len(msg.split()) <= 12 and re.search(r"\b(it|this|that|these|those|image|photo|picture|pic|screenshot)\b", msg.lower()))) and not image_request(msg):
        reply = scrub(ask_vision(hist, msg, LAST_IMG["data"]) if AI_KEY else NOKEY)
        log_add("user", msg)
        log_add("assistant", reply)
        return Response(json.dumps({"reply": reply}), mimetype="application/json")
    ip = image_request(msg)
    if ip:
        log_add("user", msg)
        log_add("assistant", "(I made an image: " + ip + ")")
        return Response(json.dumps({"reply": "Here is your image: " + ip + ". Pictures can take up to 30 seconds to appear.",
                                    "image": image_url(ip)}), mimetype="application/json")
    g.want_stream, g.voice = bool(data.get("stream")), bool(data.get("voice"))
    reply = ai_reply(msg, hist)
    if isinstance(reply, StreamJob):
        return stream_reply(reply, msg)
    reply = scrub(reply)
    if msg.strip():
        log_add("user", msg)
        if LOC_RE.search(msg.lower()):
            log_add("assistant", "(I told the user where they are.)")
        elif reply != HELP:
            log_add("assistant", reply)
    return Response(json.dumps({"reply": reply}), mimetype="application/json")


def chat_view(c):
    if c["view"]:
        return c["view"]
    # chats saved by an older version have no screen copy yet: rebuild it from the AI's memory of that chat
    return [{"r": "u" if m.get("r") == "user" else "b", "t": str(m.get("t", ""))} for m in c["log"][-60:] if m.get("t")]


def chats_state(c=None):
    c = c or chat_by_id()
    return {"ok": True, "active": c["id"], "chats": chat_list(), "view": chat_view(c)}


def clean_view(items):
    out = []
    for m in (items if isinstance(items, list) else [])[-VIEW_MAX:]:
        if not isinstance(m, dict) or m.get("r") not in ("u", "b"):
            continue
        e = {"r": m["r"], "t": str(m.get("t") or "")[:8000]}
        for k, lim in (("k", 600), ("img", 2500)):
            v = str(m.get(k) or "")
            if v and len(v) <= lim and re.match(r"(https?:|[a-z]+:|intent:)", v, re.I):
                e[k] = v
        out.append(e)
    return out


@app.route("/api/chats")
def api_chats():
    if not token_ok():
        return jres({"ok": False, "error": "Reload the XEROX page and try again."}, 403)
    r = jres(chats_state())
    r.headers["Cache-Control"] = "no-store"
    return r


@app.route("/api/chats/<act>", methods=["POST"])
def api_chats_act(act):
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        return jres({"ok": False, "error": "Bad request."}, 400)
    if not token_ok():
        return jres({"ok": False, "error": "Reload the XEROX page and try again."}, 403)
    with CHATS_LOCK:
        c = chat_by_id(str(d.get("id") or ""))
        if act == "new":
            while len(CHATS["chats"]) >= MAX_CHATS:  # drop the oldest empty chat first, otherwise the oldest chat
                gone = next((x for x in CHATS["chats"] if not x["log"] and not x["view"] and x["id"] != CHATS["active"]), CHATS["chats"][0])
                CHATS["chats"].remove(gone)
            c = _new_chat()
            CHATS["chats"].append(c)
            CHATS["active"] = c["id"]
        elif act == "switch":
            CHATS["active"] = c["id"]
        elif act == "rename":
            t = re.sub(r"\s+", " ", str(d.get("title") or "")).strip()[:40]
            if t:
                c["title"] = t
        elif act == "delete":
            if len(CHATS["chats"]) > 1:
                CHATS["chats"].remove(c)
            else:
                del c["log"][:], c["view"][:]
                c["title"] = "New chat"
            if CHATS["active"] == c["id"] or CHATS["active"] not in [x["id"] for x in CHATS["chats"]]:
                CHATS["active"] = CHATS["chats"][-1]["id"]
            c = chat_by_id()
        elif act == "save":
            if str(d.get("id") or "") != c["id"]:
                return jres({"ok": False, "error": "That chat is gone."})
            c["view"] = clean_view(d.get("view"))
            if c["title"] == "New chat":
                first = next((m["t"] for m in c["view"] if m["r"] == "u" and m["t"].strip()), "")
                if first:
                    c["title"] = re.sub(r"\s+", " ", first).strip()[:24]
        else:
            return jres({"ok": False, "error": "Unknown action."}, 400)
        chats_save()
        return jres(chats_state(c) if act != "save" else {"ok": True, "chats": chat_list()})


@app.route("/")
def home():
    r = Response(PAGE.replace("__XTOKEN__", XTOKEN).replace("__BUILD__", BUILD), mimetype="text/html")
    r.headers["Cache-Control"] = "no-store"  # always load the newest page, never an old copy
    return r


@app.route("/manifest.json")
def manifest():
    return Response(MANIFEST, mimetype="application/manifest+json")


@app.route("/sw.js")
def sw():
    return Response(SERVICE_WORKER, mimetype="application/javascript")


@app.route("/icon-192.png")
def icon192():
    return Response(base64.b64decode(ICON_192), mimetype="image/png")


@app.route("/icon-512.png")
def icon512():
    return Response(base64.b64decode(ICON_512), mimetype="image/png")


# ======================= GREETING (XEROX says hello every time you start the server) =======================
# The Pydroid console prints it right away. When you open XEROX after the server starts, it also greets you once by voice and in the chat.
BOOT_ID = secrets.token_hex(4)


def hello_text():
    hr = time.localtime().tm_hour
    part = "Good morning" if hr < 12 else "Good afternoon" if hr < 18 else "Good evening"
    name = CREATOR.split()[0] if CREATOR else ""
    s = part + (", " + name if name else "") + ". XEROX is online. It is " + time.strftime("%A, %d %B") + "."
    try:
        todo = sum(1 for t in TASKS if t.get("kind") == "todo" and t.get("status") != "done")
        failed = sum(1 for t in TASKS if t.get("kind") in ("job", "project") and t.get("status") == "failed")
        if todo:
            s += " You have %d thing%s on your to-do list." % (todo, "" if todo == 1 else "s")
        if failed:
            s += " %d job%s did not finish." % (failed, "" if failed == 1 else "s")
    except Exception:
        pass
    if not AI_KEY:
        s += " Your AI key is not set yet, so I can only answer basic commands."
    return s


@app.route("/api/hello")
def api_hello():
    r = jres({"boot": BOOT_ID, "text": hello_text()})
    r.headers["Cache-Control"] = "no-store"
    return r


if __name__ == "__main__":
    print("\n" + "=" * 44 + "\n  XEROX\n  " + hello_text() + "\n  Open http://127.0.0.1:5000 in Chrome.\n" + "=" * 44 + "\n")
    app.run(host="127.0.0.1", port=5000)
