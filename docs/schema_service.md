# Phase 2 — Schema Service

## Purpose

The Schema Service provides a trusted, cached representation of the published Power BI semantic model.

The assistant must not invent table names, column names, or measures. Later phases use this schema as the grounding layer for DAX validation and NL-to-DAX generation.

## Source files

- `data/processed/*.csv`
- `powerbi/measures.dax`
- `schema/model_card.json`

## Generated model card

`schema/model_card.json` contains:

- tables
- columns
- inferred data types
- semantic column types
- measures
- inferred relationships
- allow-list compatible references

## API endpoints

### `GET /health`

Checks whether the backend can load the schema.

### `GET /schema`

Returns the full schema payload.

### `GET /schema/allow-list`

Returns only allowed DAX references:

- table names
- column references like `'Product'[Category]`
- measure references like `[Total Sales]`

## Acceptance criteria

Phase 2 is complete when:

- `schema/model_card.json` is generated
- the schema service can load and validate it
- `/schema` returns the semantic model metadata
- tests pass
- fake references are not included in the allow-list
