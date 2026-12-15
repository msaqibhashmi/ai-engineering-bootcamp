# Rotating the API access token

The web server and the API share a secret called the access token. It is generated
once by `make up` into a git-ignored file and passed to both services.

## Rotation steps

1. Stop the stack with `make down`.
2. Delete the token file so a new one is generated on the next start.
3. Run `make up`. Both services receive the new token automatically.

Clients never hold the token: the browser only talks to the web server, which adds
the bearer header when it calls the API.

## Troubleshooting

If the API answers 401 after a rotation, one of the services is still running with
the old token. Restart the stack so both pick up the same value.
