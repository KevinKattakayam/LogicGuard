# Signing key setup and rotation

Generate keys outside the repository:

```sh
python -m scripts.security_keys --private /tmp/logicguard-signing.pem --public /tmp/logicguard-trusted.pem
```

The generator creates the private PEM exclusively with mode 0600 and prints its public key ID, never private material. Set `LOGICGUARD_SIGNING_KEY` to the private path and `LOGICGUARD_TRUSTED_PUBKEY` to an independently configured public path before starting the server. A missing signing key leaves run evidence unsigned; a missing trusted key prevents trusted signature inspection. Do not place keys in Git, the SQLite database, artifacts, frontend configuration, or LLM requests.

For rotation, generate a new pair, configure it for new runs, and retain older trusted public keys outside the repository for historical verification using the CLI/library. The prototype web verifier accepts one configured trusted key at a time; a multi-key trust store and revocation policy remain pending. A public key embedded in an uploaded envelope is never trusted automatically.
