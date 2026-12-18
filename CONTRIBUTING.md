# Contributing

Thanks for wanting to help. Here is the short version.

1. **Open an issue first.** Describe the bug or idea so we can agree on the approach before you spend time on code.
2. **Keep pull requests small.** One change per PR is easier to review and faster to merge.
3. **Use conventional commits.** For example `fix: handle empty input` or `feat: add dark mode`. PR titles should follow the same style.
4. **Run the project's checks** (see Development below) before you push.
5. **Be kind.** Everyone here follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## Development

The cartridge is built with **GB Studio CLI 4.3.2** (plus its matching build tools, GBDK 4.5.0 and SDCC 4.5.1) and Node. The host tests only need a C11 compiler and a POSIX shell. See the [README](README.md#build-the-cartridge) for toolchain details.

```sh
# Build dist/rat_bastards.gbc (uses gb-studio-cli on PATH, the standard macOS install, or $GB_STUDIO_CLI)
./scripts/build.sh
GB_STUDIO_CLI="/path/to/gb-studio/out/cli/gb-studio-cli.js" ./scripts/build.sh

# Run the host fixtures for the shared physics and control code
./tests/run.sh

# Replay a single shot (setup, angle, power, brake tick)
./tests/run.sh --shot RB1/home 57 2 16

# Print the scripted match route (compare with verification/route.json)
./tests/run.sh --route
```

You can also open `project/project.gbsproj` in GB Studio 4.3.2 and choose Run. If you change the engine or assets, rebuild the cartridge and re-run the tests, and update the [verification report](verification/REPORT.md) if the ROM changes.

Found a security problem? Please do not open a public issue. See [SECURITY.md](SECURITY.md).

By contributing, you agree that your contribution is dual licensed as MIT OR Apache-2.0 (see [LICENSE-MIT](LICENSE-MIT) and [LICENSE-APACHE](LICENSE-APACHE)), without any additional terms or conditions.
