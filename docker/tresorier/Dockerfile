# L'image du Trésorier (PO-3, DO-P8) : python et hledger 1.52.3. Aucun secret, aucun COPY.
#
# La construction est le geste AS21 du Monarque, depuis son terminal, sur l'export du commit jugé.
# L'étiquette porte les douze premiers signes du commit jugé (c, tiré du commit de 40 signes) :
#   c=$(printf '%.12s' "$C") && docker build -t "empire-tresorier:$c" "$X/docker/tresorier"
# où X est l'export du commit jugé, et docker/tresorier le contexte de construction.
#
# hledger 1.52.3 n'a pas d'archive Linux arm64 (la page de la version porte hledger-linux-x64,
# hledger-mac-arm64, hledger-mac-x64, hledger-windows-x64) : l'hôte est en arm64, l'image se
# déclare donc en amd64 et tourne sous émulation. L'archive est tirée en HTTPS, sans somme
# publiée à contrôler : `hledger --version` tourne à la construction.
FROM --platform=linux/amd64 python:3.13.9-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir /tmp/hledger \
    && curl -fsSL -o /tmp/hledger/archive.tar.gz https://github.com/simonmichael/hledger/releases/download/1.52.3/hledger-linux-x64.tar.gz \
    && tar -xzf /tmp/hledger/archive.tar.gz -C /tmp/hledger \
    && install -m 0755 "$(find /tmp/hledger -name hledger -type f | head -n 1)" /usr/local/bin/hledger \
    && rm -rf /tmp/hledger \
    && hledger --version

WORKDIR /work
