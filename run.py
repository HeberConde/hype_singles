try:
    from PySide2 import QtWidgets
    from src import main as App

    if __name__ == "__main__":
        App.main()
except Exception as e:
    import traceback
    import os
    error_msg = traceback.format_exc()
    print("-" * 60)
    print("FATAL ERROR DURING STARTUP:")
    print(error_msg)
    print("-" * 60)
    # Also write to a direct log file just in case
    with open("startup_crash.log", "w") as f:
        f.write(error_msg)
    input("Press Enter to exit...")
