/**
 * Photo de profil côté navigateur : l'image choisie est recadrée en carré et réduite à 256 px avant l'envoi.
 * Une photo de téléphone de plusieurs Mo devient ainsi un fichier de quelques dizaines de Ko, bien sous la limite
 * de 2 Mo du serveur. Le serveur ne fait jamais confiance à ce travail : il revérifie et réencode lui-même.
 */

import { api, type User } from "@/lib/api";

export const AVATAR_ACCEPT = "image/jpeg,image/png,image/webp";
const AVATAR_TYPES = new Set(AVATAR_ACCEPT.split(","));
const SIZE = 256;
/** Au-delà, le navigateur peinerait à décoder la photo d'origine (la limite du serveur porte sur l'image réduite). */
const MAX_SOURCE_BYTES = 10 * 1024 * 1024;

export class AvatarError extends Error {}

export async function prepareAvatar(file: File): Promise<Blob> {
  if (!AVATAR_TYPES.has(file.type)) throw new AvatarError("Choisissez une image JPEG, PNG ou WebP.");
  if (file.size > MAX_SOURCE_BYTES) throw new AvatarError("Image trop lourde (10 Mo maximum).");

  let bitmap: ImageBitmap;
  try {
    // « from-image » applique l'orientation de l'appareil photo (une photo prise en portrait reste droite).
    bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  } catch {
    throw new AvatarError("Cette image est illisible.");
  }
  try {
    const side = Math.min(bitmap.width, bitmap.height);
    const canvas = document.createElement("canvas");
    canvas.width = SIZE;
    canvas.height = SIZE;
    const context = canvas.getContext("2d");
    if (!context) throw new AvatarError("Ce navigateur ne peut pas préparer l'image.");
    context.imageSmoothingQuality = "high";
    context.drawImage(bitmap, (bitmap.width - side) / 2, (bitmap.height - side) / 2, side, side, 0, 0, SIZE, SIZE);
    // WebP quand le navigateur le sait ; sinon il renvoie un PNG, que le serveur accepte aussi.
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/webp", 0.85));
    if (!blob) throw new AvatarError("Ce navigateur ne peut pas préparer l'image.");
    return blob;
  } finally {
    bitmap.close();
  }
}

/** Envoie la photo préparée ; renvoie le profil à jour (avec le nouveau numéro de version). */
export function uploadAvatar(photo: Blob): Promise<User> {
  return api<User>("/me/avatar", { method: "PUT", body: photo });
}

export function deleteAvatar(): Promise<User> {
  return api<User>("/me/avatar", { method: "DELETE" });
}
