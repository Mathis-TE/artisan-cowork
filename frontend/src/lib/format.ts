/** Formats français partagés : euros, nombres, pourcentages et dates. */
import { AUJOURDHUI } from '../data/demo'

const DATE_REF_ENV = (import.meta.env.VITE_DATE_DEMO as string | undefined)?.trim()

/** Date ISO de référence (VITE_DATE_DEMO si configuré, sinon date de démo AUJOURDHUI). */
export const dateReferenceIso = () => DATE_REF_ENV || AUJOURDHUI

const eur = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' })
const eurRond = new Intl.NumberFormat('fr-FR', {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
})
const nombre = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2 })

export const formatEur = (n: number) => eur.format(n)
export const formatEurRond = (n: number) => eurRond.format(n)
export const formatNombre = (n: number) => nombre.format(n)
export const formatPct = (n: number) => `${nombre.format(n)} %`
export const formatTva = (t: number) => `${nombre.format(t)} %`

export const formatDate = (iso: string) =>
  new Date(iso).toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric' })

export const formatDateLongue = (iso: string) =>
  new Date(iso).toLocaleDateString('fr-FR', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })

/** Nombre de jours entre la date de référence (aujourd'hui ou VITE_DATE_DEMO) et une date ISO. */
export const joursAvant = (iso: string) =>
  Math.round((new Date(iso).getTime() - new Date(dateReferenceIso()).getTime()) / 86_400_000)
