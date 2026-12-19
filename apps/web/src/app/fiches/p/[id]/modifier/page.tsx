"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { PostEditor } from "@/components/blog/post-editor";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";
import type { Post } from "@/lib/communaute";

function Edit({ id }: { id: string }) {
  const [post, setPost] = useState<Post | null | false>(null);
  useEffect(() => {
    api<Post>(`/publications/${id}`).then(setPost, () => setPost(false));
  }, [id]);
  if (post === null) return <p className="px-4 py-10 text-center text-sm text-muted">Chargement…</p>;
  if (post === false || !post.moi) return <p className="px-4 py-10 text-center text-sm text-muted">Seul l&apos;auteur peut modifier cette publication.</p>;
  return <PostEditor post={post} />;
}

export default function ModifierPublicationPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <RequireAuth>
      <Edit id={id} />
    </RequireAuth>
  );
}
