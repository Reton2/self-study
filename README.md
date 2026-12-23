# Self Study courses

Deploy with [Curricle](https://github.com/Reton2/Curricle)

## Formatting & Linting

JSON Schemas in `schemas/`:

- `schemas/program.schema.json`
- `schemas/course.schema.json`

To run formatter/linter:

```bash
pip install pyyaml jsonschema

# Check formatting and schema compliance
python3 scripts/yaml_tool.py check

# Format all program.yaml and courses/*.yaml files in place
python3 scripts/yaml_tool.py format
```

The **Format & Lint YAML** workflow runs `check` on PR commit and merge to main to Validate.

## Releases

Each folder containing a `program.yaml` is released independently as a `.zip` package via [Release Please](https://github.com/googleapis/release-please) and GitHub Actions:

- Use [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `feat!:`, etc.) when changing a program folder.
- On push to `main`, Release Please opens/updates a separate Release PR per edited program (`separate-pull-requests: true`) that updates `.release-please-manifest.json`, `<program>/program.yaml` (`$.program.version`), `<program>/CHANGELOG.md`, and `<program>/version.txt`.
- Merging the Release PR creates a GitHub Release tagged `<program>-v<version>` and attaches `<program>-v<version>.zip`.

### Adding a new program folder

1. Add `<folder>/program.yaml` and `<folder>/courses/*.yaml` matching the JSON Schemas in `schemas/`.
2. Register `<folder>` in `release-please-config.json` (with `type: "yaml"` and `jsonpath: "$.program.version"`) and `.release-please-manifest.json`.
3. Run `python3 scripts/yaml_tool.py format` and `python3 scripts/yaml_tool.py check`.

## License

[MIT](LICENSE)
