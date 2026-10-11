from backend.database.neo4j_db import Neo4jDatabase

db = Neo4jDatabase()

print("URI =", db.uri)
print("DATABASE =", db.database)
print("DRIVER =", db.driver)

db.close()
