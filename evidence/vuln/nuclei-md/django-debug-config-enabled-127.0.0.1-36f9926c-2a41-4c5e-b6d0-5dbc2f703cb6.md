### Django Debug Configuration Enabled (django-debug-config-enabled) found on 127.0.0.1

----
**Details**: **django-debug-config-enabled** matched at 127.0.0.1

**Protocol**: HTTP

**Full URL**: http://127.0.0.1:8001/NON_EXISTING_PATH/

**Timestamp**: Wed Dec 23 13:36:41 +0000 UTC 2026

**Template Information**

| Key | Value |
| --- | --- |
| Name | Django Debug Configuration Enabled |
| Authors | dhiyaneshdk, hackergautam |
| Tags | django, debug, misconfig, vuln |
| Severity | medium |
| Description | Django debug configuration is enabled, which allows an attacker to obtain system configuration information such as paths or settings. |

**Request**
```http
GET /NON_EXISTING_PATH/ HTTP/1.1
Host: 127.0.0.1:8001
User-Agent: Mozilla/5.0 (X11; Linux i686; rv:1.9.5.20) Gecko/ Firefox/3.6.14
Accept: */*
Accept-Language: en
Accept-Encoding: gzip


```

**Response**
```http
HTTP/1.1 404 Not Found
Content-Length: 6607
Connection: keep-alive
Content-Type: text/html; charset=utf-8
Cross-Origin-Opener-Policy: same-origin
Date: Wed, 23 Dec 2026 13:36:41 GMT
Referrer-Policy: same-origin
Server: gunicorn
X-Content-Type-Options: nosniff
X-Frame-Options: DENY

<!DOCTYPE html>
<html lang="en">
<head>
  <meta http-equiv="content-type" content="text/html; charset=utf-8">
  <title>Page not found at /NON_EXISTING_PATH/</title>
  <meta name="color-scheme" content="light" />
  <meta name="robots" content="NONE,NOARCHIVE">
  <style>
    html * { padding:0; margin:0; }
    body * { padding:10px 20px; }
    body * * { padding:0; }
    body { font-family: sans-serif; background:#eee; color:#000; }
    body > header, body > main, body > footer { border-bottom:1px solid #ddd; }
    h1 { font-weight:normal; margin-bottom:.4em; }
    h1 small { font-size:60%; color:#666; font-weight:normal; }
    table { border:none; border-collapse: collapse; width:100%; }
    td, th { vertical-align:top; padding:2px 3px; }
    th { width:12em; text-align:right; color:#666; padding-right:.5em; }
    #info { background:#f6f6f6; }
    #info ol { margin: 0.5em 4em; }
    #info ol li { font-family: monospace; }
    #summary { background: #ffc; }
    #explanation { background:#eee; border-bottom: 0px none; }
    pre.exception_value { font-family: sans-serif; color: #575757; font-size: 1.5em; margin: 10px 0 10px 0; }
  </style>
</head>
<body>
  <header id="summary">
    <h1>Page not found <small>(404)</small></h1>
    
    <table class="meta">
      <tr>
        <th scope="row">Request Method:</th>
        <td>GET</td>
      </tr>
      <tr>
        <th scope="row">Request URL:</th>
        <td>http://127.0.0.1:8001/NON_EXISTING_PATH/</td>
      </tr>
      
    </table>
  </header>

  <main id="info">
    
      <p>
      Using the URLconf defined in <code>config.urls</code>,
      Django tried these URL patterns, in this order:
      </p>
      <ol>
        
          <li>
            
              <code>
                admin/
                [namespace='admin']
              </code>
            
          </li>
        
          <li>
            
              <code>
                
                
              </code>
            
              <code>
                
                [name='catalogue']
              </code>
            
          </li>
        
          <li>
            
              <code>
                
                
              </code>
            
              <code>
                product/&lt;slug:slug&gt;/
                [name='product']
              </code>
            
          </li>
        
          <li>
            
              <code>
                
                
              </code>
            
              <code>
                product/&lt;slug:slug&gt;/review/
                [name='review']
              </code>
            
          </li>
        
          <li>
            
              <code>
                
                
              </code>
            
              <code>
                cart/
                [name='cart']
              </code>
            
          </li>
        
          <li>
            
              <code>
                
                
              </code>
            
              <code>
                cart/add/&lt;int:product_id&gt;/
                [name='cart-add']
              </code>
            
          </li>
        
          <li>
            
              <code>
                
                
              </code>
            
              <code>
                cart/remove/&lt;int:product_id&gt;/
                [name='cart-remove']
              </code>
            
          </li>
        
          <li>
            
              <code>
                
                
              </code>
            
              <code>
                demo-payment/
                [name='demo-payment']
              </code>
            
          </li>
        
          <li>
            
              <code>
                
                
              </code>
            
              <code>
                checkout/
                [name='checkout']
              </code>
            
          </li>
        
          <li>
            
              <code>
                
                
              </code>
            
              <code>
                orders/
                [name='orders']
              </code>
            
          </li>
        
          <li>
            
              <code>
                
                
              </code>
            
              <code>
                orders/&lt;int:order_id&gt;/
                [name='order']
              </code>
            
          </li>
        
          <li>
            
              <code>
                
                
              </code>
            
              <code>
                orders/&lt;int:order_id&gt;/pay/
                [name='order-pay']
              </code>
            
          </li>
   .... Truncated ....
```


**CURL command**
```sh
curl -X 'GET' -d '' -H 'Accept: */*' -H 'Accept-Language: en' -H 'User-Agent: Mozilla/5.0 (X11; Linux i686; rv:1.9.5.20) Gecko/ Firefox/3.6.14' 'http://127.0.0.1:8001/NON_EXISTING_PATH/'
```

----

Generated by [Nuclei v3.11.1](https://github.com/projectdiscovery/nuclei)