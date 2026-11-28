# GPU tests

Version 0.1.0 has no GPU tests. The catalogue and its API never load model weights,
execute inference, or query GPU devices.

If future releases add hardware verification, tests belong here, must be marked with
`@pytest.mark.gpu`, and must document prerequisites. The default test command excludes
the `gpu` marker.