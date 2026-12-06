import { AdminPageHeader } from "@/components/AdminPageHeader";
import { AdminPlans } from "@/components/AdminPlans";
import { SiteLoadFailed } from "@/components/SiteLoadFailed";
import { pickCopy } from "@/lib/copy";
import { loadCopy } from "@/lib/server-copy";

/**
 * The admin Plans page: the Tier for everyone and the three Tiers, worded
 * by the Pricing Copy.
 *
 * @returns The page, or the error state when Copy can't be read.
 */
export default async function AdminPlansPage() {
  const copy = await loadCopy();
  if (!copy) {
    return <SiteLoadFailed />;
  }
  return (
    <>
      <AdminPageHeader
        title="Plans"
        lead="Each User has one Tier: Understand, Reflect or Act. Billing isn’t built yet, so Admins set Tiers here and on Users."
      />
      <AdminPlans copy={pickCopy(copy, ["pricing."])} />
    </>
  );
}
