"use client";

import { useParams } from "next/navigation";
import { PostView } from "@/components/blog/post-view";
import { RequireAuth } from "@/components/require-auth";

export default function PublicationPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <RequireAuth>
      <PostView key={id} id={id} />
    </RequireAuth>
  );
}
