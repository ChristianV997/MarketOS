# Dependency and image policy

MarketOS keeps the commercial core separate from adopted OSS through adapters,
optional libraries, and independently deployed sidecars. No Git submodule or
copied upstream source is permitted for an OSS candidate in the inventory.

- Every adopted OSS component has an exact reviewed reference in
  `INVENTORY.yml` and `LICENSE_MANIFEST.yml`.
- Optional profiles must use exact Python versions. The typed-agent profile is
  pinned in `requirements-oss-agents.txt`; browser automation is pinned by the
  worker Docker build argument.
- Container images must use a version tag or digest. Postiz is digest-pinned;
  image references are checked by `validate_container_pins.py`.
- Base runtime requirements remain compatibility ranges while the repository
  completes a full lockfile migration. Release artifacts must include an SBOM
  from the actual release environment.
- The CI `marketos-oss-sbom` artifact is an inventory snapshot, not a complete
  resolved-profile SBOM. `declared_requirements` lists direct entries from
  selected manifests; `python_packages` lists distributions installed in the
  interpreter that generated it. CI generates this artifact before installing
  the optional agent profile, and resolves the OSS profile in a separate job.
  Neither profile's full transitive dependency set is therefore guaranteed in
  this artifact. For release, capture and retain a resolved SBOM from each
  actual release environment; do not infer full coverage from declarations
  or a successful audit.
- CI runs strict `pip-audit` against the resolved base/test and optional-agent
  environments, and separately against `requirements-oss.txt` in an isolated
  job. The OSS worker is not installed into the core or test environment.
  A known vulnerability blocks delivery until remediated or formally handled
  outside this repository's source policy.
- Dependabot checks Python dependencies, Docker images, and GitHub Actions
  weekly. Review updates against the OSS inventory before merging, especially
  sidecar image and restricted-license changes.
- Releases must retain `THIRD_PARTY_NOTICES.md`, the license manifest, and the
  generated SBOM. New or changed candidates require review of direct and
  transitive licenses, security posture, ownership, rollback, and attribution.
