# CT Annotation Platform

Böngészőalapú CT szelet annotáló platform NPZ formátumú fájlokhoz.

## Indítás

### Előfeltételek

- [Docker](https://docs.docker.com/get-docker/) + [Docker Compose v2](https://docs.docker.com/compose/)

### 1. Konfiguráció

```bash
cp .env.example .env
```

A `.env` fájlban cseréld le ezeket:

```env
JWT_SECRET_KEY=<legalabb-32-karakter-veletlenszeru-szoveg>
POSTGRES_PASSWORD=<eros-jelszo>
STORAGE_SECRET=<tetszoleges-titkos-kulcs>

# Ha más gépről is akarod elérni, írd be a szerver LAN IP-jét:
PUBLIC_BACKEND_URL=http://localhost:8081
```

Gyors kulcsgenerálás:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

### 2. Indítás

```bash
docker compose up -d --build
```

### 3. Adatbázis migrálás

```bash
docker compose exec backend alembic upgrade head
```

### 4. Admin felhasználó létrehozása

```bash
docker compose exec backend python seed_admin.py \
  --username admin \
  --email admin@example.com \
  --password <jelszo>
```

### 5. Megnyitás

| Szolgáltatás | URL |
|---|---|
| Webalkalmazás | http://localhost:3000 |
| API dokumentáció | http://localhost:8081/docs |

---

## Leállítás

```bash
docker compose down
```

> **Adatok törlése** (visszafordíthatatlan):
> ```bash
> docker compose down -v
> ```

---

## Használat röviden

1. Jelentkezz be admin fiókkal
2. **Datasets** → tölts fel NPZ fájlokat
3. **Jobs** → hozz létre feladatot, rendelj hozzá CT fájlokat
4. **Jobs** → rendeld hozzá egy annotátorhoz
5. Az annotátor megnyitja a job-ot, az egyes CT fájlok melletti **Annotate** gombra kattint
6. A viewerben ecsettel fest szeletről szeletre, majd menti a munkát
7. Reviewer elfogadja vagy visszaküldi az annotációt
