### Missing Cookie SameSite Strict (missing-cookie-samesite-strict) found on 127.0.0.1

----
**Details**: **missing-cookie-samesite-strict** matched at 127.0.0.1

**Protocol**: HTTP

**Full URL**: http://127.0.0.1:8001

**Timestamp**: Wed Dec 23 13:38:09 +0000 UTC 2026

**Template Information**

| Key | Value |
| --- | --- |
| Name | Missing Cookie SameSite Strict |
| Authors | lucky0x0d, pulsesecurity.co.nz |
| Tags | misconfig, samesite, cookie, vuln |
| Severity | info |
| Description | Identified cookies that lacked the samesite=strict attribute, which prevented enforcement of restrictions on cross-domain cookie transmission.<br> |
| CVSS-Metrics | [CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N](https://www.first.org/cvss/calculator/3.1#CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N) |
| CWE-ID | [CWE-693](https://cwe.mitre.org/data/definitions/693.html) |
| CVSS-Score | 0.00 |

**Request**
```http
GET / HTTP/1.1
Host: 127.0.0.1:8001
User-Agent: Mozilla/5.0 (Windows NT 6.2; rv:128.12) Gecko/20100101 Firefox/128.12
Accept: */*
Accept-Language: en
Accept-Encoding: gzip


```

**Response**
```http
HTTP/1.1 200 OK
Content-Length: 12865
Connection: keep-alive
Content-Security-Policy: default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'unsafe-inline'
Content-Type: text/html; charset=utf-8
Cross-Origin-Opener-Policy: same-origin
Date: Wed, 23 Dec 2026 13:38:08 GMT
Referrer-Policy: same-origin
Server: gunicorn
Set-Cookie: ***
Vary: Cookie
X-Content-Type-Options: nosniff
X-Frame-Options: DENY

<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Keyhole</title>
  <link rel="icon" href="/static/shop/favicon.svg" type="image/svg+xml">
  <script src="/static/admin/js/theme.js"></script>
  <script src="/static/shop/password.js" defer></script>
  <link rel="stylesheet" href="/static/shop/design-system.css">
  <link rel="stylesheet" href="/static/shop/style.css">
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header class="bar">
    <a class="brand" href="/"><svg class="logo" viewBox="0 0 24 24" aria-hidden="true"><rect width="24" height="24" rx="7"/><path d="M12 5a4 4 0 0 1 2 7.5l1 6.5H9l1-6.5A4 4 0 0 1 12 5z"/></svg>
Keyhole</a>
    <form class="search" role="search" action="/">
      <label class="hidden" for="q">Search products</label>
      <input id="q" type="search" name="q" value="" maxlength="100" placeholder="Search products">
      <button aria-label="Search"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6"/><path d="m20 20-4.7-4.7"/></svg></button>
    </form>
    <nav aria-label="Main">
      
        <a href="/accounts/login/">Log in</a>
        <a href="/accounts/register/">Register</a>
      
      <a class="cart" href="/cart/">Cart</a>
      <button type="button" class="theme-toggle">
  <svg class="when-auto" viewBox="0 0 24 24" role="img" aria-label="Theme: same as your device"><rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8m-4-4v4"/></svg>
  <svg class="when-light" viewBox="0 0 24 24" role="img" aria-label="Theme: light"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
  <svg class="when-dark" viewBox="0 0 24 24" role="img" aria-label="Theme: dark"><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5z"/></svg>
</button>

    </nav>
  </header>
  <main id="main">
    
    
<h1 class="lead">Keyhole. <span>Hardware that keeps your network and your data yours.</span></h1>
<ul class="bento">
  
  <li class="tile">
  <div>
    <h2><a href="/product/security-key/">Security key</a></h2>
    <p>Sign in with one touch, over USB-C or NFC. Phishing sites can&#x27;t copy it.</p>
  </div>
  <img class="picture" src="/static/shop/products/key.webp" width="1000" height="1000" alt="" id="picture-security-key">

  <div class="buy">
    <span>1,490 UAH</span>
    <form method="post" action="/cart/add/1/"><input type="hidden" name="csrfmiddlewaretoken" value="MO59tR6Q0gipvaGNP0fBDhdwm8QSPcWBbUismhAyGl1DZLqpNS3kGMs3DjjYRw5F"><input type="hidden" name="quantity" value="1"><button aria-label="Buy Security key">Buy</button></form>
    
  </div>
</li>

  
  <li class="tile category">
    <h2><a href="?category=security">Security</a></h2>
    <img class="picture" src="/static/shop/products/security.webp" width="1000" height="1000" alt="">

  </li>
  
  <li class="tile category">
    <h2><a href="?category=network">Networking</a></h2>
    <img class="picture" src="/static/shop/products/network.webp" width="1000" height="1000" alt="">

  </li>
  
  <li class="tile category">
    <h2><a href="?category=workshop">Workshop</a></h2>
    <img class="picture" src="/static/shop/products/workshop.webp" width="1000" height="1000" alt="">

  </li>
  
  
  <li class="tile">
  <div>
    <h2><a href="/product/travel-router/">Travel VPN router</a></h2>
    <p>Puts every device you travel with behind your own VPN, even on hotel Wi-Fi.</p>
  </div>
  <img class="picture" src="/static/shop/products/router.webp" width="1000" height="1000" alt="" id="picture-travel-router" loading="lazy">

  <div class="buy">
    <span>3,490 UAH</span>
    <form method="post" action="/cart/add/2/"><input type="hidden" name="csrfmiddlewaretoken" value="MO59tR6Q0gipvaGNP0fBDhdwm8QSPcWBbUismhAyGl1DZLqpNS3kGMs3DjjYRw5F"><input type="hidden" name="quantity" value="1"><button aria-label="Buy Travel VPN router">Buy</button></form>
    
  </div>
</li>

  
  
  <li class="tile">
  <div>
    <h2><a href="/product/encrypted-drive/">Encrypted USB drive</a></h2>
    <p>Type a PIN on the drive to unlock it. Ten wrong tries wipe the data.</p>
  </div>
  <img class="picture" src="/static/shop/products/drive.webp" width="1000" height="1000" alt="" id="picture-encrypted-drive" loading="lazy">

  <div class="buy">
    <span>2,990 UAH</span>
    <form method="post" action="/cart/add/3/"><input type="hidden" name="csrfmiddlewaretoken" value="MO59tR6Q0gipvaGNP0fBDhdwm8QSPcWBbUismhAyGl1DZLqpNS3kGMs3DjjYRw5F"><input type="hidden" name="quantity" value="1"><butto.... Truncated ....
```

**Extra Information**

**Extracted results:**

- lab_csrftoken=zgnt3AESQfToELUM82YTdFpHrlDgcuje; expires=Wed, 22 Dec 2027 13:38:08 GMT; HttpOnly; Max-Age=31449600; Path=/; SameSite=Lax


References: 
- https://pulsesecurity.co.nz/articles/samesite-lax-csrf

**CURL command**
```sh
curl -X 'GET' -d '' -H 'Accept: */*' -H 'Accept-Language: en' -H 'User-Agent: Mozilla/5.0 (Windows NT 6.2; rv:128.12) Gecko/20100101 Firefox/128.12' 'http://127.0.0.1:8001'
```

----

Generated by [Nuclei v3.11.1](https://github.com/projectdiscovery/nuclei)