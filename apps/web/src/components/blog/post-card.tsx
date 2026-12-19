"use client";

/** Carte d'une publication dans le fil (Fiches > Publications) et sur le profil public d'un membre. */

import { BookmarkIcon, ChatBubbleOvalLeftIcon, HeartIcon } from "@heroicons/react/24/outline";
import { BookmarkIcon as BookmarkSolid } from "@heroicons/react/24/solid";
import Link from "next/link";
import { MemberAvatar } from "@/components/user-avatar";
import { POST_TYPES, type PostCard as Card, mediaUrl, relativeWhen } from "@/lib/communaute";
import { moduleLabel } from "@/lib/modules";

type Props = { post: Card; onBookmark?: () => void; compact?: boolean };

export function PostCard({ post, onBookmark, compact = false }: Props) {
  const kind = POST_TYPES[post.type] ?? POST_TYPES.astuce;
  const href = `/fiches/p/${post.id}`;
  return (
    <article className="panel overflow-hidden transition hover:border-brand/40 hover:shadow-md">
      {post.couverture && !compact && (
        <Link href={href} tabIndex={-1} aria-hidden>
          {/* eslint-disable-next-line @next/next/no-img-element -- image servie avec le cookie de session */}
          <img src={mediaUrl(post.couverture)} alt="" loading="lazy" className="h-44 w-full object-cover" />
        </Link>
      )}
      <div className="p-4 sm:p-5">
        <div className="flex items-center gap-2 text-xs text-muted">
          {post.auteur ? (
            <Link href={`/membres/${encodeURIComponent(post.auteur.pseudo)}`} className="flex min-w-0 items-center gap-2 hover:text-foreground">
              <MemberAvatar member={post.auteur} size={28} />
              <span className="truncate font-semibold text-foreground">{post.auteur.pseudo}</span>
              {post.auteur.equipe && <span className="rounded bg-teal/10 px-1 text-[10px] text-teal">Équipe</span>}
            </Link>
          ) : (
            <span>Membre</span>
          )}
          <span aria-hidden>·</span>
          <time dateTime={post.at}>{relativeWhen(post.at)}</time>
          {!post.publiee && <span className="chip border-accent/40 text-accent">Brouillon</span>}
          {post.masquee && <span className="chip border-bad/40 text-bad">Masquée</span>}
        </div>
        <Link href={href} className="group mt-2 block">
          <h2 className="font-display text-lg leading-snug font-semibold group-hover:text-brand">{post.titre}</h2>
          {!compact && post.extrait && <p className="mt-1 line-clamp-3 text-sm text-muted">{post.extrait}</p>}
        </Link>
        <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
          <span className="chip">
            {kind.icon} {kind.label}
          </span>
          {post.module && <span className="chip">{moduleLabel(post.module)}</span>}
          <span className="text-muted">{post.lecture_min} min de lecture</span>
          <span className="ml-auto flex items-center gap-3 text-muted">
            <span className="inline-flex items-center gap-1" aria-label={`${post.reactions} réactions`}>
              <HeartIcon className="h-4 w-4" aria-hidden /> {post.reactions}
            </span>
            <span className="inline-flex items-center gap-1" aria-label={`${post.commentaires} commentaires`}>
              <ChatBubbleOvalLeftIcon className="h-4 w-4" aria-hidden /> {post.commentaires}
            </span>
            {onBookmark && (
              <button type="button" onClick={onBookmark} aria-pressed={post.enregistree} aria-label={post.enregistree ? "Retirer des enregistrements" : "Enregistrer"} className="hover:text-brand">
                {post.enregistree ? <BookmarkSolid className="h-4 w-4 text-brand" /> : <BookmarkIcon className="h-4 w-4" />}
              </button>
            )}
          </span>
        </div>
      </div>
    </article>
  );
}
