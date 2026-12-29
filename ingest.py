from retrieval import CHUNKS_PATH, Retriever, load_chunks


def main() -> None:
    chunks = load_chunks()
    Retriever(chunks)
    print(f"Índice listo: {len(chunks)} documentos de {CHUNKS_PATH.name}")


if __name__ == "__main__":
    main()
