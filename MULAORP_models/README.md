# MULAORP models

Each folder contains the C++ implementation of one MULAORP variant, using IBM ILOG Concert Technology with CPLEX 20.1.0, its Makefile, and the instances of the states solved with it (folder `instancias`).

## Running an instance

In the folder of the variant, where `XX` is the state abbreviation:

```
make
./run instancias/XX.txt instancias/nomes-XX.txt --R 60 --distMax 180
```

## Instances solved by each variant

### Coverage maximization

The variants MULAORP, MULAORP-1, MULAORP-2, MULAORP-3, MULAORP-4, MULAORP-6, MULAORP-7, MULAORP-9, MULAORP-10, MULAORP-11, MULAORP-12, MULAORP-14, and MULAORP-15 solve the following instances:

- AC (Acre)
- AM (Amazonas)
- BA (Bahia)
- CE (Ceará)
- ES (Espírito Santo)
- GO (Goiás)
- MA (Maranhão)
- MG (Minas Gerais)
- MS (Mato Grosso do Sul)
- MT (Mato Grosso)
- PA (Pará)
- PE (Pernambuco)
- PR (Paraná)
- RJ (Rio de Janeiro)
- RN (Rio Grande do Norte)
- RS (Rio Grande do Sul)
- SC (Santa Catarina)
- SP (São Paulo)

### Distance minimization

The variants MULAORP-5, MULAORP-8, and MULAORP-13 solve the following instances:

- AL (Alagoas)
- AP (Amapá)
- PB (Paraíba)
- PI (Piauí)
- RO (Rondônia)
- RR (Roraima)
- SE (Sergipe)
- TO (Tocantins)
