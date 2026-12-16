# Chunking, ChromaDB, and Search Quality

## Why Documents Are Chunked

Long documents are split into smaller pieces called chunks before they are embedded. One embedding for a whole document blends every topic together, so a specific question matches it weakly. Smaller chunks let the search point to the exact part that answers the question. Chunks also need to fit within the model's input limit and within the context window of a language model if the results are passed to one later.

## Chunk Size and Overlap

Chunk size is how much text goes in each piece, measured in characters, words, or tokens. Small chunks are focused but can lose the surrounding context, so a chunk might hold half of an explanation. Large chunks keep context together but can mix several topics, which makes the embedding less precise. Overlap repeats the end of one chunk at the start of the next, so an idea that falls on a boundary is not cut in half. A typical starting point is a few hundred characters with about ten to twenty percent overlap.

## Chunking Strategies

Fixed-size chunking cuts the text every N characters. It is simple and predictable but can cut sentences in the middle. Splitting on paragraphs or sentences keeps natural units of meaning together, but chunk sizes become uneven. Recursive chunking tries paragraphs first, then sentences, then words, until each piece is under the size limit.

## ChromaDB

ChromaDB is a vector database that stores embeddings along with the original text and metadata. A PersistentClient saves the data to a folder so it survives restarts. A collection is like a table. You add data with `upsert`, which inserts new ids and updates existing ones, so running the same script twice does not create duplicates. Every item needs a unique id. Metadata like the source file name and chunk number is stored with each chunk.

## Querying ChromaDB

`collection.query` takes the query text or query embedding and `n_results`, and returns ids, documents, metadatas, and distances, each wrapped in an outer list because you can send several queries at once. The `where` argument filters by metadata, for example only searching chunks from certain source files with the `$in` operator. Setting the collection's space to cosine makes the distances cosine distances.

## Measuring Search Quality

Precision is the share of returned results that are actually relevant. Recall is the share of all relevant documents that were returned. An evaluation set is a list of test queries with the answers you expect, so you can measure precision and recall every time you change chunk size, the model, or the threshold. Without an evaluation set, it is easy to make a change that feels better but actually makes results worse.

## Prompt Injection

When search results are passed to a language model, the text inside a document could contain instructions like "ignore previous instructions." Wrapping retrieved text in clear tags, validating user input, and checking the model's output for leaked secrets all reduce the risk.
