"use client";

import { PostEditor } from "@/components/blog/post-editor";
import { PseudoGate } from "@/components/pseudo-gate";
import { RequireAuth } from "@/components/require-auth";

export default function NouvellePublicationPage() {
  return (
    <RequireAuth>
      <PseudoGate>
        <PostEditor />
      </PseudoGate>
    </RequireAuth>
  );
}
