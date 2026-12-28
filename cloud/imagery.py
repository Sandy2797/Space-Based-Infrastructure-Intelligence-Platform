"""Private Area 9 review derivatives. Years are filename hints only."""
import hashlib
import json
import os

import requests
from fastapi import APIRouter, Depends, HTTPException, Response
from security.dependencies import require_roles
from security.authorization.rbac import Role

router = APIRouter(prefix="/api/v1/pilot-imagery", dependencies=[Depends(require_roles(Role.ADMIN))])
VIEWS = {
    "2022.webp": "9a9e2a9a699e3e9026e878cde182327c01d4c833c1332a4ad094f4e9a8615903",
    "2026.webp": "3efae623e7d1776a637f27f6c65e544de321cdcaa740d239d2cc9bd2d21303b4",
    "2022.png": "fdd31b0f43a2bbd46ebc0ba5471589bbcac563edb22505cc0a3096e2bcef7d8c",
    "2026.png": "48938ff094799dfffec6820efbb390c5d69ed26cb9faf496904db3c0474827ee"
}
ORIGINALS = {
    "2022": "0df053e06d35aacf72c1a8e16308e3435df45063803ed6dba9a7da87d3e2a7f6",
    "2026": "ce647143161b385bcc1b46b242e34daf57ea92891f9b3baf2cd1c003529fa706"
}


def read_view(name):
    digest = VIEWS[name]
    return read_object(f"area-9/display-v1/{digest}/{name}", digest)


def read_object(key, digest):
    from requests_aws4auth import AWS4Auth
    config = json.loads(os.environ["NAC_STORAGE_READER"])
    url = f"{config['endpoint']}/nac-pilot-imagery/{key}"
    auth = AWS4Auth(config["id"], config["secret"], "us-east-1", "s3")
    with requests.get(url, auth=auth, timeout=(4, 18), allow_redirects=False) as r:
        if r.status_code != 200 or hashlib.sha256(r.content).hexdigest() != digest:
            raise ValueError(f"Storage verification failed ({r.status_code})")
        return r.content


@router.get("")
def catalog():
    return ORIGINALS


@router.get("/{name}")
def view(name: str):
    if name not in VIEWS:
        raise HTTPException(404)
    try:
        content = read_view(name)
    except (KeyError, ValueError, requests.RequestException):
        raise HTTPException(503, "Imagery temporarily unavailable") from None
    return Response(content, media_type="image/" + name.split(".")[-1],
                    headers={"Cache-Control": "private, no-store"})
