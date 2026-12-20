"use client";

import Link from "next/link";
import { useState } from "react";
import { AvatarPicker } from "@/components/avatar-picker";
import { RequireAuth } from "@/components/require-auth";
import { UserAvatar } from "@/components/user-avatar";
import { ApiError, api, type User } from "@/lib/api";
import { deleteAvatar, uploadAvatar } from "@/lib/avatar";
import { useSession } from "@/lib/session";

function Settings() {
  const { user, setUser } = useSession();
  const [message, setMessage] = useState<string | null>(null);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [pwMessage, setPwMessage] = useState<string | null>(null);
  const [pseudo, setPseudo] = useState(user?.pseudo ?? "");
  const [bio, setBio] = useState(user?.bio ?? "");
  const [resetPassword, setResetPassword] = useState("");
  const [resetMessage, setResetMessage] = useState<string | null>(null);
  if (!user) return null;

  async function save(changes: Partial<User>) {
    setMessage(null);
    try {
      setUser(await api<User>("/me/preferences", { method: "PATCH", body: changes }));
      setMessage("Réglage enregistré.");
    } catch (e) {
      setMessage(e instanceof ApiError ? e.message : "Enregistrement impossible.");
    }
  }

  async function removePhoto() {
    setMessage(null);
    try {
      setUser(await deleteAvatar());
      setMessage("Photo supprimée.");
    } catch (e) {
      setMessage(e instanceof ApiError ? e.message : "Suppression impossible.");
    }
  }

  async function changePassword() {
    setPwMessage(null);
    try {
      await api("/me/mot-de-passe", { method: "POST", body: { current_password: current, new_password: next } });
      setCurrent("");
      setNext("");
      setPwMessage("Mot de passe changé. Vos autres appareils devront se reconnecter.");
    } catch (e) {
      setPwMessage(e instanceof ApiError ? e.message : "Changement impossible.");
    }
  }

  return (
    <div className="mx-auto max-w-2xl px-4 py-8">
      <p className="label">Réglages</p>
      <h1 className="mt-1 text-2xl font-semibold">Préférences</h1>
      {message && <p className="mt-3 text-sm text-muted" role="status">{message}</p>}

      <section id="photo" className="panel mt-6 scroll-mt-20 space-y-3 p-5">
        <h2 className="font-semibold">Photo de profil</h2>
        <AvatarPicker
          showPreview={false}
          label={user.avatar_version > 0 ? "Changer la photo" : "Ajouter une photo"}
          placeholder={<UserAvatar user={user} size={72} />}
          onPick={async (photo) => {
            if (!photo) return;
            setMessage(null);
            setUser(await uploadAvatar(photo));
            setMessage("Photo enregistrée.");
          }}
        />
        {user.avatar_version > 0 && (
          <button type="button" onClick={removePhoto} className="text-sm text-muted underline hover:text-foreground">
            Supprimer la photo
          </button>
        )}
        <p className="text-xs text-muted">Pour l&apos;instant, votre photo n&apos;est visible que par vous.</p>
      </section>

      <section className="panel mt-6 space-y-4 p-5">
        <label className="block text-sm">
          Thème
          <select className="field" value={user.theme} onChange={(e) => save({ theme: e.target.value as User["theme"] })}>
            <option value="system">Système</option>
            <option value="light">Clair</option>
            <option value="dark">Sombre</option>
          </select>
        </label>
        <label className="block text-sm">
          Objectif quotidien (minutes)
          <select
            className="field"
            value={user.daily_goal_minutes}
            onChange={(e) => save({ daily_goal_minutes: Number(e.target.value) })}
          >
            {[15, 30, 45, 60, 90, 120].map((m) => (
              <option key={m} value={m}>
                {m} min
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          Heure du rappel quotidien
          <select
            className="field"
            value={user.reminder_hour ?? -1}
            onChange={(e) => save({ reminder_hour: Number(e.target.value) })}
          >
            <option value={-1}>Pas de rappel</option>
            {Array.from({ length: 24 }, (_, h) => (
              <option key={h} value={h}>
                {String(h).padStart(2, "0")} h
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={user.reduced_motion} onChange={(e) => save({ reduced_motion: e.target.checked })} />
          Réduire les animations
        </label>
      </section>

      <section className="panel mt-6 space-y-2 p-5">
        <label className="block text-sm">
          Langue d&apos;Odoo dans les labs
          <select
            className="field"
            value={user.lab_lang}
            onChange={(e) => save({ lab_lang: e.target.value as User["lab_lang"] })}
          >
            <option value="fr_FR">Français</option>
            <option value="en_US">English</option>
          </select>
        </label>
        <p className="text-xs text-muted">
          S&apos;applique aux prochaines instances (labs, Aventure, bac à sable). Dans une instance déjà ouverte, changez
          la langue depuis vos préférences Odoo.
        </p>
      </section>

      <section className="panel mt-6 space-y-4 p-5">
        <h2 className="font-semibold">Profil public et classement</h2>
        <p className="text-sm text-muted">
          Les autres membres voient votre pseudo, votre photo, votre grade, votre bio, vos publications et votre vitrine — jamais votre nom ni votre e-mail.
          {user.pseudo && (
            <>
              {" "}
              <Link href={`/membres/${encodeURIComponent(user.pseudo)}`} className="font-semibold text-brand">
                Voir mon profil
              </Link>
            </>
          )}
        </p>
        <label className="block text-sm">
          Pseudo (visible des autres apprenants, jamais votre nom)
          <span className="mt-1 flex gap-2">
            <input
              className="field"
              value={pseudo}
              maxLength={24}
              pattern="[A-Za-z0-9_.\-]{3,24}"
              onChange={(e) => setPseudo(e.target.value)}
            />
            <button type="button" className="btn-secondary" disabled={pseudo.length < 3} onClick={() => save({ pseudo })}>
              Enregistrer
            </button>
          </span>
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={user.leaderboard_opt_in}
            onChange={(e) => save({ leaderboard_opt_in: e.target.checked })}
          />
          Participer au classement
        </label>
        <label className="block text-sm">
          Bio ({bio.length}/280)
          <textarea
            className="field min-h-20"
            maxLength={280}
            value={bio}
            onChange={(e) => setBio(e.target.value)}
            placeholder="Consultante en reconversion, passionnée par les achats et la logistique."
          />
          <button type="button" className="btn-secondary mt-2" disabled={bio === (user.bio ?? "")} onClick={() => save({ bio })}>
            Enregistrer la bio
          </button>
        </label>
      </section>

      <section className="panel mt-6 space-y-3 p-5">
        <h2 className="font-semibold">Messagerie</h2>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={user.accepts_connections} onChange={(e) => save({ accepts_connections: e.target.checked })} />
          Recevoir des demandes de connexion
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={user.message_email} onChange={(e) => save({ message_email: e.target.checked })} />
          M&apos;envoyer un e-mail quand un message privé reste non lu 15 minutes (au plus un par conversation et par jour)
        </label>
      </section>

      <section className="panel mt-6 space-y-3 p-5">
        <h2 className="font-semibold">Mot de passe</h2>
        <input
          className="field"
          type="password"
          autoComplete="current-password"
          placeholder="Mot de passe actuel"
          value={current}
          onChange={(e) => setCurrent(e.target.value)}
        />
        <input
          className="field"
          type="password"
          autoComplete="new-password"
          placeholder="Nouveau mot de passe (12 caractères minimum)"
          minLength={12}
          value={next}
          onChange={(e) => setNext(e.target.value)}
        />
        <button type="button" className="btn-primary" disabled={!current || next.length < 12} onClick={changePassword}>
          Changer le mot de passe
        </button>
        {pwMessage && <p className="text-sm text-muted">{pwMessage}</p>}
      </section>

      <section className="panel mt-6 space-y-3 border-bad/40 p-5">
        <h2 className="font-semibold text-bad">Recommencer la formation</h2>
        <p className="text-sm text-muted">
          Efface les leçons validées, les tests de niveau, l&apos;XP et la série. Les grades, certificats et médailles
          déjà obtenus restent acquis. Action irréversible.
        </p>
        <input
          className="field"
          type="password"
          autoComplete="current-password"
          placeholder="Mot de passe pour confirmer"
          value={resetPassword}
          onChange={(e) => setResetPassword(e.target.value)}
        />
        <button
          type="button"
          className="btn-secondary border-bad text-bad"
          disabled={!resetPassword}
          onClick={async () => {
            if (!window.confirm("Remettre votre progression à zéro ? Cette action est irréversible.")) return;
            try {
              await api("/me/reinitialiser-progression", { method: "POST", body: { password: resetPassword } });
              setUser({ ...user, xp: 0 });
              setResetPassword("");
              setResetMessage("Progression remise à zéro.");
            } catch (e) {
              setResetMessage(e instanceof ApiError ? e.message : "Réinitialisation impossible.");
            }
          }}
        >
          Remettre ma progression à zéro
        </button>
        {resetMessage && <p className="text-sm text-muted">{resetMessage}</p>}
      </section>
    </div>
  );
}

export default function ReglagesPage() {
  return (
    <RequireAuth>
      <Settings />
    </RequireAuth>
  );
}
