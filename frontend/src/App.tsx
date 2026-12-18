/**
 * Routes de l'application. Toutes passent par <Garde> (connexion de Bruno) ; toutes sauf le document de devis
 * imprimable s'affichent dans <AppLayout> (menu latéral).
 */
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AppLayout } from './components/AppLayout'
import { Garde } from './components/Garde'
import { Dashboard } from './pages/Dashboard'
import { PreDevisListe } from './pages/PreDevisListe'
import { PreDevisEditeur } from './pages/PreDevisEditeur'
import { Partenariats } from './pages/Partenariats'
import { Comptabilite } from './pages/Comptabilite'
import { Alertes } from './pages/Alertes'
import { Copilote } from './pages/Copilote'
import { DevisDocument } from './pages/DevisDocument'
import { Affaires } from './pages/Affaires'
import { ClientFiche } from './pages/ClientFiche'
import { DevisRevue } from './pages/DevisRevue'
import { DevisVocal } from './pages/DevisVocal'
import { Factures } from './pages/Factures'
import { Planning } from './pages/Planning'

/** Arbre des routes : une route par page de pages/. */
export default function App() {
  return (
    <BrowserRouter>
      <Garde>
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={<Dashboard />} />
          <Route path="affaires" element={<Affaires />} />
          <Route path="clients/:id" element={<ClientFiche />} />
          <Route path="affaires/:id/devis" element={<DevisRevue />} />
          <Route path="pre-devis" element={<PreDevisListe />} />
          <Route path="pre-devis/nouveau" element={<PreDevisEditeur />} />
          <Route path="pre-devis/vocal" element={<DevisVocal />} />
          <Route path="pre-devis/:numero" element={<PreDevisEditeur />} />
          <Route path="question" element={<Copilote />} />
          <Route path="partenariats" element={<Partenariats />} />
          <Route path="comptabilite" element={<Comptabilite />} />
          <Route path="factures" element={<Factures />} />
          <Route path="planning" element={<Planning />} />
          <Route path="alertes" element={<Alertes />} />
        </Route>
        {/* Hors de la mise en page de l'appli : le document s'imprime seul. */}
        <Route path="devis/:numero" element={<DevisDocument />} />
      </Routes>
      </Garde>
    </BrowserRouter>
  )
}
