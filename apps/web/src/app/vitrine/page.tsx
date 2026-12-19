import { redirect } from "next/navigation";

/** La vitrine est désormais une section de Campus : les anciens liens /vitrine y mènent. */
export default function VitrinePage() {
  redirect("/campus#vitrine");
}
