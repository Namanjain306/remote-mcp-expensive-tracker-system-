from fastmcp import FastMCP
import os
import aiosqlite
import tempfile

TEMP_DIR = tempfile.gettempdir()
DB_PATH = os.path.join(os.path.dirname(__file__), "expenses.db")
CATEGORIES_PATH = os.path.join(os.path.dirname(__file__), "categories.json")

mcp = FastMCP("ExpenseTracker")

async def init_db():
    async with aiosqlite.connect(DB_PATH) as c:
        await c.execute("""
            CREATE TABLE IF NOT EXISTS expenses(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT DEFAULT '',
                note TEXT DEFAULT ''
            )
        """)
        await c.commit()

@mcp.tool()
async def add_expense(date, amount, category, subcategory="", note=""):
    """Add a new expense entry to the database."""
    async with aiosqlite.connect(DB_PATH) as c:
        cur = await c.execute(
            "INSERT INTO expenses(date, amount, category, subcategory, note) VALUES (?,?,?,?,?)",
            (date, amount, category, subcategory, note)
        )
        await c.commit()
        return {"status": "ok", "id": cur.lastrowid}

@mcp.tool()
async def list_expenses(start_date, end_date):
    """List expense entries within an inclusive date range."""
    async with aiosqlite.connect(DB_PATH) as c:
        c.row_factory = aiosqlite.Row
        cur = await c.execute(
            """
            SELECT id, date, amount, category, subcategory, note
            FROM expenses
            WHERE date BETWEEN ? AND ?
            ORDER BY date DESC
            """,
            (start_date, end_date)
        )
        rows = await cur.fetchall()
        return [dict(row) for row in rows]

@mcp.tool()
async def delete_expense(expense_id: int):
    """Delete an expense entry by its ID."""
    async with aiosqlite.connect(DB_PATH) as c:
        cur = await c.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        await c.commit()
        if cur.rowcount == 0:
            return {"status": "error", "message": f"No expense found with id {expense_id}"}
        return {"status": "ok", "deleted_id": expense_id}

@mcp.tool()
async def edit_expense(expense_id: int, date=None, amount=None, category=None, subcategory=None, note=None):
    """
    Edit an existing expense entry by its ID.
    Only the fields you pass will be updated; omitted fields stay unchanged.
    """
    async with aiosqlite.connect(DB_PATH) as c:
        c.row_factory = aiosqlite.Row
        cur = await c.execute(
            "SELECT id, date, amount, category, subcategory, note FROM expenses WHERE id = ?",
            (expense_id,)
        )
        row = await cur.fetchone()
        if not row:
            return {"status": "error", "message": f"No expense found with id {expense_id}"}

        existing = dict(row)

        updated = {
            "date":        date        if date        is not None else existing["date"],
            "amount":      amount      if amount      is not None else existing["amount"],
            "category":    category    if category    is not None else existing["category"],
            "subcategory": subcategory if subcategory is not None else existing["subcategory"],
            "note":        note        if note        is not None else existing["note"],
        }

        await c.execute(
            """
            UPDATE expenses
            SET date=?, amount=?, category=?, subcategory=?, note=?
            WHERE id=?
            """,
            (updated["date"], updated["amount"], updated["category"],
             updated["subcategory"], updated["note"], expense_id)
        )
        await c.commit()
        return {"status": "ok", "updated": {**updated, "id": expense_id}}

@mcp.tool()
async def summarize(start_date, end_date, category=None):
    """Summarize expenses by category within an inclusive date range."""
    async with aiosqlite.connect(DB_PATH) as c:
        c.row_factory = aiosqlite.Row
        query = """
            SELECT category, SUM(amount) AS total_amount
            FROM expenses
            WHERE date BETWEEN ? AND ?
        """
        params = [start_date, end_date]

        if category:
            query += " AND category = ?"
            params.append(category)

        query += " GROUP BY category ORDER BY category ASC"

        cur = await c.execute(query, params)
        rows = await cur.fetchall()
        return [dict(row) for row in rows]

@mcp.resource("expense://categories", mime_type="application/json")
async def categories():
    """Read categories fresh each time so you can edit the file without restarting."""
    with open(CATEGORIES_PATH, "r", encoding="utf-8") as f:
        return f.read()

if __name__ == "__main__":
    import asyncio
    asyncio.run(init_db())  # DB initialize karo server start hone se pehle
    mcp.run(transport="http", host="0.0.0.0", port=8000)