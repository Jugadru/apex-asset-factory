"""Exact semantic component correspondence, independent of mesh order."""
from asset_factory.legacy_authored_chain import require
from asset_factory.authored_mesh_contract import unpack,rows

def inventory(doc,buf):
    nodes=doc["nodes"]; materials=doc["materials"]
    names=[n.get("name") for n in nodes]
    matnames=[m.get("name") for m in materials]
    for values in (names,matnames):
        require(all(isinstance(v,str) and v for v in values) and len(set(values))==len(values),
                "missing or duplicate component/material names")
    roots=sorted(names[i] for i in doc["scenes"][doc["scene"]]["nodes"])
    parts={}; transforms={}
    for node,name in zip(nodes,names):
        require("mesh" in node,"unsupported non-mesh component")
        transforms[name]={k:node.get(k,default) for k,default in
            (("matrix",None),("translation",[0,0,0]),("rotation",[0,0,0,1]),("scale",[1,1,1]))}
        transforms[name]["children"]=sorted(names[i] for i in node.get("children",[]))
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            require(prim.get("mode",4)==4,"nontriangle projection primitive")
            key=(name,matnames[prim["material"]])
            pos=rows(doc,buf,prim["attributes"]["POSITION"],3)
            normals=rows(doc,buf,prim["attributes"]["NORMAL"],3)
            ids=[r[0] for r in rows(doc,buf,prim["indices"],1)]
            require(len(pos)==len(normals) and len(ids)%3==0 and ids and all(0<=i<len(pos) for i in ids),
                    "projection geometry input")
            item=parts.setdefault(key,{"positions":[],"normals":[],"faces":[]})
            base=len(item["positions"])
            item["positions"].extend(pos);item["normals"].extend(normals)
            item["faces"].extend(tuple(base+i for i in ids[j:j+3]) for j in range(0,len(ids),3))
    require(bool(parts),"empty projection inventory")
    return {"roots":roots,"transforms":transforms,"parts":parts}

def pair(source,target):
    require(source["roots"]==target["roots"] and source["transforms"]==target["transforms"],
            "projection component transform or hierarchy drift")
    require(source["parts"].keys()==target["parts"].keys(),"projection component/material correspondence drift")
    return sorted(source["parts"])

def load(path):
    return inventory(*unpack(path.read_bytes()))
