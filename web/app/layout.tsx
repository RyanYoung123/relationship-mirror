import type { Metadata } from "next";
import DisclaimerFooter from "@/components/DisclaimerFooter";
import SplashScreen from "@/components/SplashScreen";
import "./globals.css";

export const metadata: Metadata = {
  title: "照见 Mirror",
  description: "把关系困惑拆成可观察事实与可追溯推演的关系分析工具。",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="zh-CN">
      <body>
        <SplashScreen />
        <div className="app-shell">{children}</div>
        <DisclaimerFooter />
      </body>
    </html>
  );
}
