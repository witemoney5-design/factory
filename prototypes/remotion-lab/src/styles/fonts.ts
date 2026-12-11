import { loadFont } from "@remotion/fonts";
import { staticFile } from "remotion";
// Fonts are self-hosted (SIL Open Font License) so renders never depend on the network.
const files: [string, string, string][] = [
  ["Anton", "normal", "400"], ["SpaceGrotesk", "normal", "400"], ["SpaceGrotesk", "normal", "700"],
  ["Inter", "normal", "400"], ["Inter", "normal", "800"], ["Inter", "normal", "900"],
  ["JetBrainsMono", "normal", "400"], ["PlayfairDisplay", "normal", "400"], ["PlayfairDisplay", "normal", "700"],
];
for (const [fam, style, weight] of files) {
  loadFont({ family: fam, url: staticFile(`fonts/${fam}-${style}-${weight}.woff2`), weight, style });
}
export const family = { Anton: "Anton", SpaceGrotesk: "SpaceGrotesk", Inter: "Inter", JetBrainsMono: "JetBrainsMono", PlayfairDisplay: "PlayfairDisplay" };
