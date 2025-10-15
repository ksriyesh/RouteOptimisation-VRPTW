import './globals.css'
import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'Route Optimizer',
  description: 'Optimize delivery routes with real-time HERE API integration',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body className="bg-gray-50">{children}</body>
    </html>
  )
}

