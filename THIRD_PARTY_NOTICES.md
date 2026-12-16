# Third-party attribution and license review

This candidate contains no copied Oscar application or reproduction code. The Oscar case summary attributes the upstream project and pull requests; private supporting evidence is unavailable here. Application screenshots show owner-created synthetic data. Confirm image and diagram authorship before publication.

Direct Python dependency metadata from the clean candidate install: FastAPI 0.168.1 (MIT), Pydantic 2.14.4 (MIT), Uvicorn 0.58.0 (BSD-3-Clause), and cryptography 51.0.1 (Apache-2.0 OR BSD-3-Clause). Test dependencies: pytest 9.2.0 (MIT), httpx 0.29.0 (BSD-3-Clause), and Hypothesis 6.177.0 (MPL-2.0).

Direct frontend package metadata from `npm ci`: React and React DOM 19.3.1 (MIT), TypeScript 5.9.3 (Apache-2.0), Vite 8.4.2 (MIT), Vitest 5.1.2 (MIT), jsdom 26.1.0 (MIT), `@vitejs/plugin-react` 6.3.1 (MIT), and `@testing-library/react` 16.3.3 (MIT). The lockfile records the full dependency tree. Verify transitive package notices and any distributed bundles before publication.

The public judge build bundles React, React DOM, and Scheduler. Their upstream MIT copyright and license texts ship with the Pages artifact as `third-party-notices.txt`. The source release does not bundle the backend environment or the authenticated frontend build.

LogicGuard’s original project code is licensed under Apache 2.0. See [LICENSE](LICENSE). Third-party material retains its applicable license and attribution.
