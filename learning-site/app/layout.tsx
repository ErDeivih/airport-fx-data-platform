import type { Metadata } from 'next';
import { Geist, Geist_Mono } from 'next/font/google';
import './globals.css';

const geistSans = Geist({
  variable: '--font-geist-sans',
  subsets: ['latin'],
});

const geistMono = Geist_Mono({
  variable: '--font-geist-mono',
  subsets: ['latin'],
});

export const metadata: Metadata = {
  metadataBase: new URL(
    'https://data-flight-school-fx.davidpeve01.chatgpt.site',
  ),
  title: 'Data Flight School · fx-aeropuertos',
  description:
    'Guía interactiva para aprender ingeniería de datos construyendo una plataforma real.',
  openGraph: {
    title: 'Data Flight School · fx-aeropuertos',
    description:
      'De una API pública a una decisión: aprende capas, código, fallos silenciosos y pruebas.',
    type: 'website',
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="es">
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased`}
      >
        {children}
      </body>
    </html>
  );
}
