DOCUMENTS = [
    {
        "title": "平均单笔销售额",
        "text": (
            "平均单笔销售额等于已知销售额合计除以有有效销售额的订单数。"
            "缺失或无效的金额不参与平均。"
        ),
    },
    {
        "title": "缺失销售额",
        "text": (
            "缺失或无法转换成数字的销售额按未知处理。"
            "这笔订单仍计入订单总数，未知金额不按零计算。"
        ),
    },
    {
        "title": "销售额排名",
        "text": (
            "项目按已知销售额合计给商品类别排名。"
            "销售额完全未知的类别不参加排名。样例没有商品销量字段。"
        ),
    },
    {
        "title": "销售额与利润",
        "text": (
            "revenue 是单笔订单的销售额。"
            "当前样例 CSV 没有成本列，无法用它计算利润。"
        ),
    },
]


def retrieve_documents(question, client):
    """按语义相似度返回与问题最相关的两条资料。"""
    document_texts = [
        f"{document['title']}\n{document['text']}"
        for document in DOCUMENTS
    ]

    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=[question] + document_texts,
    )

    vectors = {item.index: item.embedding for item in response.data}
    question_vector = vectors[0]
    matches = []

    for index, document in enumerate(DOCUMENTS, start=1):
        document_vector = vectors[index]
        score = sum(a * b for a, b in zip(question_vector, document_vector))
        matches.append((score, document))

    matches.sort(key=lambda match: match[0], reverse=True)
    return [document for _, document in matches[:2]]