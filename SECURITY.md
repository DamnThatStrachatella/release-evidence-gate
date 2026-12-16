# Security

This runner executes trusted local commands. It is not a sandbox and should not
be given an unreviewed profile, hostile repository or agent-generated command.
Use a disposable OS-isolated environment without credentials for such work.

The source-change workflow copies only explicitly reviewed fixture files and runs known recipes. A copied directory is not an OS sandbox. Owner checks live outside that directory but are not OS-permission protected. Do not pass hostile/generated code to it.

Review/approval actor labels are trusted inputs, not authenticated identities. Hash bindings detect checkpoint differences, not privileged forgery or transient changes restored between checks. Outputs are unsigned local evidence. Acceptance exports a patch and never applies it to the original source or deploys it.

No external service, model provider or customer data is needed for the demo.
Keep generated logs local until reviewed: command output may contain sensitive
information. Do not put credentials in configuration, arguments or project files.

If you find a vulnerability, contact the repository owner privately through an
available private channel. Do not publish credentials or personal data in issues.

See [architecture boundaries](docs/architecture.md) for what the environment
filter, timeout cleanup, report hash and CI do not guarantee.
