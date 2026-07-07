// Seeds one local "agent" (a Models row) for development.
// Safe: with DRY_RUN=true the placeholder Lighter key is never used to trade.
//
//   bun run scripts/seed.ts
//
import { PrismaClient } from "../generated/prisma/client";
const prisma = new PrismaClient();

const NAME = "local-dev-agent";

const existing = await prisma.models.findFirst({ where: { name: NAME } });
if (existing) {
  console.log(`Model "${NAME}" already exists (id=${existing.id}). Nothing to do.`);
} else {
  const model = await prisma.models.create({
    data: {
      name: NAME,
      // OpenAI model slug (client is wired to OpenAI directly).
      openRoutermodelName: "gpt-5.5",
      // Placeholder — NOT a real Lighter key. Only used when DRY_RUN=false.
      lighterApiKey: "PLACEHOLDER_LIGHTER_PRIVATE_KEY",
      // Placeholder account index. Real portfolio reads will be empty for this.
      accountIndex: "999999999",
    },
  });
  console.log(`Seeded model "${model.name}" (id=${model.id}).`);
}

await prisma.$disconnect();
