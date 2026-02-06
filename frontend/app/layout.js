import "./globals.css";

export const metadata = {
  title: "OutreachPal",
  description: "Personal outreach automation dashboard"
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
