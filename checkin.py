#!/usr/bin/env python3
"""jarvisai.to 每日签到：refresh token 换 access token → 领当日额度 → 轮换 refresh token 写回 secret。"""
import base64
import json
import os
import sys
import urllib.error
import urllib.request

BASE = "https://jarvisai.to"
RT = (os.environ.get("JARVIS_REFRESH_TOKEN") or "").strip()
GH_PAT = (os.environ.get("GH_PAT") or "").strip()
REPO = os.environ.get("GITHUB_REPOSITORY", "")


def req(url, data=None, headers=None, method=None):
    h = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
    h.update(headers or {})
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(url, data=body, headers=h,
                               method=method or ("POST" if body is not None else "GET"))
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def main():
    if not RT:
        print("ERROR: JARVIS_REFRESH_TOKEN 为空")
        return 1

    # 1) refresh token -> access token（refresh token 会轮换）
    s, b = req(f"{BASE}/api/v1/auth/refresh", {"refresh_token": RT})
    if s != 200:
        print(f"REFRESH FAILED {s} {b[:400]}")
        return 1
    d = json.loads(b).get("data") or {}
    at = d.get("access_token") or ""
    new_rt = d.get("refresh_token") or RT
    if not at:
        print(f"NO ACCESS TOKEN {b[:300]}")
        return 1

    # 2) 签到
    s2, b2 = req(f"{BASE}/perks/api/checkin", {},
                 {"Authorization": f"Bearer {at}"})
    print(f"CHECKIN {s2} {b2[:300]}")
    already = "已领" in b2 or "already" in b2.lower()
    ok = s2 in (200, 201) or already
    if not ok:
        print("CHECKIN FAILED")

    # 3) 状态
    s3, b3 = req(f"{BASE}/perks/api/status", None,
                 {"Authorization": f"Bearer {at}"})
    if s3 == 200:
        ck = (json.loads(b3).get("checkin") or {})
        print(f"STATUS done={ck.get('done')} streak={ck.get('streak')} "
              f"today={ck.get('amount')} tomorrow={ck.get('tomorrow')}")
    else:
        print(f"STATUS {s3} {b3[:200]}")

    # 4) 把轮换后的 refresh token 写回 Actions secret
    if new_rt != RT:
        rt_out = (os.environ.get("RT_OUT") or "").strip()
        if rt_out:
            with open(rt_out, "w") as f:
                f.write(new_rt)
            print(f"RT_OUT written -> {rt_out}")
        if not (GH_PAT and REPO):
            print("WARN: refresh token 已轮换但没配 GH_PAT，secret 未更新")
            return 0 if ok else 1
        s4, b4 = req(f"https://api.github.com/repos/{REPO}/actions/secrets/public-key",
                     None, {"Authorization": f"token {GH_PAT}"})
        if s4 != 200:
            print(f"PUBKEY FAILED {s4} {b4[:200]}")
            return 1
        key = json.loads(b4)
        from nacl import encoding, public
        sealed = public.SealedBox(
            public.PublicKey(key["key"].encode(), encoding.Base64Encoder())
        ).encrypt(new_rt.encode())
        s5, b5 = req(f"https://api.github.com/repos/{REPO}/actions/secrets/JARVIS_REFRESH_TOKEN",
                     {"encrypted_value": base64.b64encode(sealed).decode(),
                      "key_id": key["key_id"]},
                     {"Authorization": f"token {GH_PAT}"}, method="PUT")
        print(f"SECRET ROTATE {s5} {'ok' if s5 in (201, 204) else b5[:200]}")
        if s5 not in (201, 204):
            return 1

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
