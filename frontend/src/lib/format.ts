import { AUJOURDHUI } from '../data/demo'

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

/** Nombre de jours entre aujourd'hui (date de maquette) et une date ISO. */
export const joursAvant = (iso: string) =>
  Math.round((new Date(iso).getTime() - new Date(AUJOURDHUI).getTime()) / 86_400_000)
