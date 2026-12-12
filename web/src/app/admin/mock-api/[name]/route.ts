import fs from "fs";
import path from "path";
import { NextResponse } from "next/server";

function findFixturePath(name: string): string | null {
  const candidates = [
    path.resolve(process.cwd(), "..", "contracts", "fixtures", `${name}.json`),
    path.resolve(process.cwd(), "contracts", "fixtures", `${name}.json`),
  ];
  return candidates.find((p) => fs.existsSync(p)) ?? null;
}

export async function GET(
  _req: Request,
  context: { params: Promise<{ name: string }> }
) {
  const { name } = await context.params;
  if (!/^[a-z0-9_]+$/.test(name)) {
    return NextResponse.json({ error: "Invalid fixture name" }, { status: 400 });
  }

  const filePath = findFixturePath(name);
  if (!filePath) {
    return NextResponse.json({ error: "Fixture not found" }, { status: 404 });
  }

  const raw = fs.readFileSync(filePath, "utf-8");
  return new NextResponse(raw, {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}
