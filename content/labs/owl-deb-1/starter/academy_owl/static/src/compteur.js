// À écrire : le composant OWL « Compteur ».
//
// Pistes :
// - importez Component et useState depuis "@odoo/owl", et registry depuis "@web/core/registry" ;
// - une classe qui hérite de Component, avec « static template = "academy_owl.Compteur" » ;
// - dans setup(), créez l'état : this.state = useState({ valeur: 0 }) ;
// - une méthode (par exemple incrementer) qui ajoute 1 à this.state.valeur ;
// - enfin, enregistrez la classe : registry.category("actions").add("academy_owl.compteur", Compteur) ;
//   ce nom est celui que l'action cliente de views/actions.xml appelle.
