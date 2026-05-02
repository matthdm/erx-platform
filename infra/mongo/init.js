// MongoDB initialization — runs once on first container start.
// Creates the application database user with least-privilege access.
// Root credentials come from MONGO_INITDB_ROOT_* env vars in compose.

db = db.getSiblingDB(process.env.MONGO_INITDB_DATABASE || "erx_platform");

db.createUser({
  user: process.env.MONGO_APP_USER || "erx_app",
  pwd:  process.env.MONGO_APP_PASSWORD || "changeme_app",
  roles: [{ role: "readWrite", db: process.env.MONGO_INITDB_DATABASE || "erx_platform" }],
});

print("MongoDB: erx_platform database user created.");
