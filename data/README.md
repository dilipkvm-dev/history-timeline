# Data

Scripts that import historical events into the database, plus the raw files they read from.

- **Import scripts** live in this folder.
- **Raw downloaded files** go in `data/raw/`, which git ignores so large files aren't committed.
- **Sources and licences:** every record must keep where it came from (source) and the
  licence it was published under.
- **Years** are stored as signed whole numbers: BCE is negative and there is no year 0
  (1 BCE = `-1`, 1 CE = `1`).
- **Status:** no scripts yet.
