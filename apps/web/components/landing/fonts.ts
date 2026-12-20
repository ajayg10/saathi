import { Caveat, Plus_Jakarta_Sans, Space_Grotesk, Space_Mono } from "next/font/google";

const grotesk = Space_Grotesk({ subsets: ["latin"], weight: ["500", "600", "700"], variable: "--lf-grotesk", display: "swap" });
const jakarta = Plus_Jakarta_Sans({ subsets: ["latin"], weight: ["400", "500", "600", "700"], variable: "--lf-jakarta", display: "swap" });
const mono = Space_Mono({ subsets: ["latin"], weight: ["400", "700"], variable: "--lf-mono", display: "swap" });
const caveat = Caveat({ subsets: ["latin"], weight: ["600"], variable: "--lf-caveat", display: "swap" });

export const fontVars = [grotesk.variable, jakarta.variable, mono.variable, caveat.variable].join(" ");
