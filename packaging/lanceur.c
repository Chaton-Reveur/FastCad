/*
 * Lanceur de FastCad (exécutable principal de FastCad.app).
 *
 * Il prépare l'environnement puis se remplace par le binaire FreeCAD du paquet :
 *   - FREECAD_USER_HOME : profil séparé de FreeCAD classique
 *     (~/Library/Application Support/FastCad), quel que soit le mode de lancement ;
 *   - migration : les modules FastCad des anciennes installations (copiés dans le
 *     profil) sont mis de côté, car ils masqueraient ceux de l'application.
 *
 * Un exécutable compilé plutôt qu'un script : signature simple et fiable.
 * (Les variables PYTHON* seraient sans effet : le Python de FreeCAD ignore
 * l'environnement. Les .pyc sont gérés par la précompilation et Mod/Conception/Init.py.)
 */
#include <errno.h>
#include <limits.h>
#include <pwd.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#ifdef __APPLE__
#include <mach-o/dyld.h>
#endif

/* snprintf qui refuse de tronquer un chemin (renvoie -1 si trop long). */
__attribute__((format(printf, 3, 4)))
static int chemin(char *dest, size_t taille, const char *format, ...) {
    va_list args;
    va_start(args, format);
    int n = vsnprintf(dest, taille, format, args);
    va_end(args);
    if (n < 0 || (size_t)n >= taille) {
        fprintf(stderr, "FastCad : chemin trop long\n");
        return -1;
    }
    return 0;
}

static int est_dossier(const char *chemin) {
    struct stat st;
    return stat(chemin, &st) == 0 && S_ISDIR(st.st_mode);
}

static int est_fichier(const char *chemin) {
    struct stat st;
    return stat(chemin, &st) == 0 && S_ISREG(st.st_mode);
}

static void creer_dossier(const char *chemin) {
    if (mkdir(chemin, 0755) != 0 && errno != EEXIST)
        fprintf(stderr, "FastCad : impossible de créer %s (%s)\n", chemin, strerror(errno));
}

/* Met de côté profil/Mod/<nom> s'il vient d'une ancienne installation de FastCad
 * (reconnu à un fichier témoin) : il passerait avant les modules de l'application. */
static void mettre_de_cote(const char *profil, const char *nom, const char *temoin) {
    char source[PATH_MAX], test[PATH_MAX], dossier[PATH_MAX], cible[PATH_MAX];
    if (chemin(source, sizeof source, "%s/Mod/%s", profil, nom) ||
        chemin(test, sizeof test, "%s/%s", source, temoin))
        return;
    if (!est_dossier(source) || !est_fichier(test))
        return;
    if (chemin(dossier, sizeof dossier, "%s/Ancienne installation", profil) ||
        chemin(cible, sizeof cible, "%s/Mod-%s-%ld", dossier, nom, (long)time(NULL)))
        return;
    creer_dossier(dossier);
    if (rename(source, cible) == 0)
        fprintf(stderr, "FastCad : ancien module %s déplacé vers %s\n", nom, cible);
    else
        fprintf(stderr, "FastCad : impossible de déplacer %s (%s)\n", source, strerror(errno));
}

static int chemin_executable(char *sortie, size_t taille) {
    char brut[PATH_MAX];
#ifdef __APPLE__
    uint32_t n = sizeof brut;
    if (_NSGetExecutablePath(brut, &n) != 0)
        return -1;
#else
    ssize_t n = readlink("/proc/self/exe", brut, sizeof brut - 1);
    if (n < 0)
        return -1;
    brut[n] = '\0';
#endif
    if (realpath(brut, sortie) == NULL)
        return chemin(sortie, taille, "%s", brut);
    return 0;
}

int main(int argc, char **argv) {
    (void)argc;
    char ici[PATH_MAX], freecad[PATH_MAX], profil[PATH_MAX], tampon[PATH_MAX];

    if (chemin_executable(ici, sizeof ici) != 0) {
        fprintf(stderr, "FastCad : chemin de l'application introuvable\n");
        return 1;
    }
    char *barre = strrchr(ici, '/');
    if (barre == NULL)
        return 1;
    *barre = '\0';                                   /* .../FastCad.app/Contents/MacOS */
    if (chemin(freecad, sizeof freecad, "%s/FreeCAD", ici))
        return 1;

    const char *maison = getenv("HOME");
    if (maison == NULL || *maison == '\0') {
        struct passwd *pw = getpwuid(getuid());
        maison = pw ? pw->pw_dir : "/tmp";
    }

    const char *force = getenv("FASTCAD_PROFIL");    /* pour les essais */
    int ok = (force != NULL && *force != '\0')
        ? chemin(profil, sizeof profil, "%s", force)
        : chemin(profil, sizeof profil, "%s/Library/Application Support/FastCad", maison);
    if (ok != 0)
        return 1;

    if (chemin(tampon, sizeof tampon, "%s/Library", maison) == 0)
        creer_dossier(tampon);
    if (chemin(tampon, sizeof tampon, "%s/Library/Application Support", maison) == 0)
        creer_dossier(tampon);
    creer_dossier(profil);

    mettre_de_cote(profil, "FastCad", "fastcad_config.py");
    mettre_de_cote(profil, "Conception", "concept_geom.py");

    setenv("FREECAD_USER_HOME", profil, 1);

    argv[0] = freecad;
    execv(freecad, argv);
    fprintf(stderr, "FastCad : lancement de %s impossible (%s)\n", freecad, strerror(errno));
    return 127;
}
