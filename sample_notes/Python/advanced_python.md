# Advanced Python and Data Handling

## List Comprehensions

A list comprehension builds a new list in one line. Instead of creating an empty list and appending in a loop, you can write `squares = [n * n for n in range(10)]`. You can add a filter at the end: `evens = [n for n in numbers if n % 2 == 0]`. Dictionary comprehensions work the same way with curly braces, like `{name: len(name) for name in names}`. Comprehensions are easier to read when they are short. If one needs several conditions or nested loops, a normal for loop is usually clearer.

## Lambda, map, filter, and sorted

A lambda is a small function without a name, written on one line. It is mostly used as an argument to another function. For example, `sorted(users, key=lambda u: u["age"])` sorts a list of dictionaries by age. The map function applies a function to every item, and filter keeps only the items where the function returns True. In most cases a comprehension does the same job and reads better.

## Working with Files

The `with open("file.txt") as f:` pattern opens a file and closes it automatically when the block ends, even if an error happens. Mode "r" reads, "w" writes and replaces the file, and "a" adds to the end. Reading a whole file into a string uses `f.read()`, and looping over `f` gives you one line at a time, which uses less memory for large files. The pathlib module gives you a Path object that makes it easy to join folders, list files with `glob`, and read text with `read_text()`.

## JSON and CSV

JSON is the format most APIs use to send data. The json module converts between JSON text and Python objects: `json.loads` turns a string into a dictionary, and `json.dumps` turns a dictionary into a string. `json.load` and `json.dump` do the same with files. CSV files hold rows of data separated by commas. The csv module has a DictReader that gives you each row as a dictionary using the header row as keys, which is much easier than splitting strings by hand.

## Classes and Objects

A class is a blueprint for creating objects that bundle data and behavior together. The `__init__` method runs when an object is created and sets its starting attributes using `self`. Methods are functions defined inside the class that work with that object's data. Inheritance lets a new class reuse an existing class and add or change behavior. For example, a SavingsAccount class can inherit from BankAccount and add an interest method.

## Virtual Environments and Packages

A virtual environment keeps each project's packages separate so one project's versions do not break another. You create one with `python -m venv venv` and activate it before installing anything. Packages are installed with pip, and `pip freeze > requirements.txt` saves the exact versions so someone else can recreate the same setup with `pip install -r requirements.txt`.

## Pandas Basics

Pandas is a library for working with tables of data. A DataFrame is like a spreadsheet in Python with rows and named columns. You can load a CSV with `pd.read_csv`, look at the first rows with `head()`, filter rows with a condition like `df[df["price"] > 100]`, and group data with `groupby` to calculate totals or averages per category.
