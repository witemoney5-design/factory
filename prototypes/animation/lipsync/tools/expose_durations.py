"""Expose Kokoro's per-token duration prediction as a second ONNX output.

The onnx-community Kokoro-82M-v1.0-ONNX graph computes integer durations (frames per input token)
inside the encoder (`/encoder/Gather_output_0`, after Round and Clip) but only outputs `waveform`.
This copies the model and adds that tensor as output `durations`. Weights and every computed value
are unchanged, so the waveform is bit-identical (verified in tts_durations.mjs --verify).

Usage: python expose_durations.py <model.onnx> <out.onnx>     (needs the `onnx` package, Apache-2.0)
"""
import sys

import onnx
from onnx import TensorProto, helper

TENSOR = "/encoder/Gather_output_0"


def main(src, dst):
    m = onnx.load(src)
    g = m.graph
    producer = next(n for n in g.node if TENSOR in n.output)
    cast = next(n for n in g.node if n.output[0] == producer.input[0])
    to = next(a.i for a in cast.attribute if a.name == "to") if cast.op_type == "Cast" else TensorProto.INT64
    g.output.append(helper.make_tensor_value_info(TENSOR, to, None))
    # keep the original name too, as an Identity -> "durations"
    g.node.append(helper.make_node("Identity", [TENSOR], ["durations"], name="expose_durations"))
    g.output.append(helper.make_tensor_value_info("durations", to, None))
    g.output.remove(next(o for o in g.output if o.name == TENSOR))
    onnx.save(m, dst)
    print("wrote", dst, "durations dtype", TensorProto.DataType.Name(to))


if __name__ == "__main__":
    main(*sys.argv[1:3])
