import { redirect } from "next/navigation";

/** L'ancienne discussion par grade est devenue la messagerie (les espaces de grade y sont des groupes officiels). */
export default function DiscussionPage() {
  redirect("/messagerie");
}
