from database import check_database_connection

if check_database_connection():
    print("Pactora MongoDB connected successfully!")
else:
    print("MongoDB connection failed.")