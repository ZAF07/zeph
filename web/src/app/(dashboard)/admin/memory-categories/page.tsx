import { AdminPageHeader } from "@/components/AdminPageHeader";
import { LifeAreasManager } from "@/components/LifeAreasManager";
import { MemoryCategoriesManager } from "@/components/MemoryCategoriesManager";

/**
 * The admin Memory Categories page: how Zeph sorts what it remembers, by
 * kind of fact (Memory Categories) and by part of life (life areas).
 *
 * @returns The page.
 */
export default function AdminMemoryCategoriesPage() {
  return (
    <>
      <AdminPageHeader
        title="Memory Categories"
        lead="How Zeph sorts what it remembers: by kind of fact (categories) and by part of life (life areas, below). Names appear to Users on their Memories page. Categories can’t be deleted, because Memory Items belong to them: archive one instead. Life areas are fixed: only their name and description can change."
      />
      <MemoryCategoriesManager />
      <LifeAreasManager />
    </>
  );
}
