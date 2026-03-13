import nextConfig from "eslint-config-next";

// Add coverage to ignores so generated report files are not linted
const config = Array.isArray(nextConfig) ? [...nextConfig] : [nextConfig];
const last = config[config.length - 1];
if (last && last.ignores) {
  last.ignores = [...last.ignores, "coverage/**"];
} else {
  config.push({ ignores: ["coverage/**"] });
}

export default config;
