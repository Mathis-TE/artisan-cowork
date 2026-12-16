// Planning des poses tenu dans la plateforme : ajout, planification, heures réelles et incidents.
import type { Pose } from './metier'
import { requete } from './client'

export interface PoseIn {
  semaine: string
  jour: string
  equipe: string
  client_nom: string
  adresse: string
  ouvrage: string
  heures_prevues: number
  heures_reelles: number | null
  note_incident: string
  affaire_id: number | null
}

export interface FormulairePose {
  semaine: string
  jour: string
  equipe: string
  clientNom: string
  adresse: string
  ouvrage: string
  heuresPrevues: string
  heuresReelles: string
  noteIncident: string
  affaireId: number | null
}

export const poseVide: FormulairePose = {
  semaine: '', jour: '', equipe: '', clientNom: '', adresse: '', ouvrage: '',
  heuresPrevues: '', heuresReelles: '', noteIncident: '', affaireId: null,
}

const nombre = (s: string) => Number(s.trim().replace(/\s/g, '').replace(',', '.'))
const texte = (n: number | null) => (n === null ? '' : String(n).replace('.', ','))

export function versPoseIn(f: FormulairePose): PoseIn {
  return {
    semaine: f.semaine.trim(),
    jour: f.jour.trim(),
    equipe: f.equipe.trim(),
    client_nom: f.clientNom.trim(),
    adresse: f.adresse.trim(),
    ouvrage: f.ouvrage.trim(),
    heures_prevues: nombre(f.heuresPrevues),
    heures_reelles: f.heuresReelles.trim() ? nombre(f.heuresReelles) : null,
    note_incident: f.noteIncident.trim(),
    affaire_id: f.affaireId,
  }
}

export function depuisPose(p: Pose): FormulairePose {
  return {
    semaine: p.semaine, jour: p.jour, equipe: p.equipe, clientNom: p.client_nom, adresse: p.adresse,
    ouvrage: p.ouvrage, heuresPrevues: texte(p.heures_prevues), heuresReelles: texte(p.heures_reelles),
    noteIncident: p.note_incident, affaireId: p.affaire_id,
  }
}

export const planning = {
  ajouter: (p: PoseIn) => requete<Pose>('/crm/planning/poses', { method: 'POST', body: JSON.stringify(p) }),
  modifier: (id: number, p: PoseIn) => requete<Pose>(`/crm/planning/poses/${id}`, { method: 'PUT', body: JSON.stringify(p) }),
  supprimer: (id: number) => requete<void>(`/crm/planning/poses/${id}`, { method: 'DELETE' }),
}
