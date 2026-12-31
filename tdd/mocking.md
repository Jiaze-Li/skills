# External dependencies

Use a disposable directory for file tests when possible. Substitute a remote
service only at the boundary the caller uses. Derive the response from a
sanitized recording, a documented example or a contract check. Include real
failure shapes, such as an incomplete result with an error. Check the behavior
the user observes and report any integration you could not exercise.

If replacing a private helper is necessary to observe the outcome, first check
whether the public operation exposes the promised result.
