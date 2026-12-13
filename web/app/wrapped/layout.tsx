import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Beach, Please! Wrapped · HOOKLAB",
  description: "Alege concertele la care ai fost și primește un clip de 15 s, gata de postat.",
};

export default function WrappedLayout({ children }: LayoutProps<"/wrapped">) {
  return children;
}
