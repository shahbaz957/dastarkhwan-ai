This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [Montserrat](https://fonts.google.com/specimen/Montserrat) via `next/font` as the global UI typeface.

## Design system

- **Tokens** live in `src/app/globals.css` (`:root` CSS variables + Tailwind `@theme` mappings). Change colors, radii, and admin palette in one place.
- **Reusable UI** is in `src/components/ui/` (`Button`, `Card`, `Badge`, `Input`, `Alert`, typography helpers, etc.). Prefer these over ad-hoc classes on customer screens.
- **Admin helpers** use the same token file (`.admin-card`, `.admin-btn-*`, `text-admin-*` utilities) and `src/app/admin/_components/AdminUI.tsx` for page-level patterns.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
