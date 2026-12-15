# Rate limiting

The API applies a sliding-window rate limit per client address. The default is 30
requests per minute and can be changed with the `RATE_LIMIT_PER_MIN` setting.

When a client exceeds the limit the API answers with HTTP 429 and the web app shows
a short message asking the user to retry. Model providers have their own limits; a
provider 429 is translated into the same friendly message.

The client address comes from the web server, which forwards it only when it runs
behind a known number of trusted reverse proxies.
