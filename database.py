import mysql.connector
print("Connecting using localhost...",mysql.connector)


db = mysql.connector.connect(
    host='localhost',
    port=3306,
    user='root',
    password='root',
    database='personal_records',
    connection_timeout=5,
    use_pure=True
)



print("✅ Connected successfully!")

cursor = db.cursor