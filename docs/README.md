# Wraith documentation

- [ARCHITECTURE.md](./ARCHITECTURE.md): the parts of the system and how an analysis moves through them.
- [API.md](./API.md): the REST API, its limits and its error codes.
- [SECURITY.md](./SECURITY.md): what happens to the text people enter, the protections in place and the known gaps.
- [DEPLOYMENT_ARCHITECTURE_AND_OPERATIONS.md](./DEPLOYMENT_ARCHITECTURE_AND_OPERATIONS.md): the live setup on Vercel and Fly.io.

## Where the text goes

The scenario a visitor enters is sent to an outside language model: hosted Qwen models, reached through the Hugging Face router. Do not enter names or other personal details. The game theory calculation itself runs in this project's own code on the backend.
