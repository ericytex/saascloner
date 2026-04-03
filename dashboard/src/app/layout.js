import "./globals.css";

export const metadata = {
  title: "TrustMRR Radar — SaaS Intelligence Platform",
  description: "Discover and analyze high-performing SaaS businesses",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

